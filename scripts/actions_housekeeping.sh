#!/usr/bin/env bash
# Repository-scoped maintenance only. No private dataset or external storage access.
set -euo pipefail
[[ "${GITHUB_REPOSITORY:-}" == AdityaSreevatsaK/Taiyou-Manga-Storage-Controller ]]
[[ "${GITHUB_REF:-}" == refs/heads/master && "${GITHUB_ACTOR:-}" == AdityaSreevatsaK ]]
[[ "${MODE:-}" == inventory || "${MODE:-}" == prune-reviewed ]]
repo="repos/$GITHUB_REPOSITORY"
runs=$(gh api --paginate --slurp "$repo/actions/runs?per_page=100" | jq '[.[].workflow_runs[]]')
artifacts=$(gh api --paginate --slurp "$repo/actions/artifacts?per_page=100" | jq '[.[].artifacts[]]')
echo "$artifacts" | jq '{artifacts:length,artifactBytes:([.[].size_in_bytes]|add//0)}'
echo "$runs" | jq '{runs:length,active:([.[]|select(.status!="completed")]|length)}'
# Exact audited skipped-only IDs. All successful, failed and cancelled operations are retained.
reviewed=(47398680125 47394224125 45827678167 45827492666 47504682918 47410537291 47400051586 47504682902 47398679196 47395982097)
deleted=0
if [[ "$MODE" == prune-reviewed ]]; then
  for id in "${reviewed[@]}"; do
    if ! jq -e --argjson id "$id" 'any(.[]; .id==$id and .status=="completed" and .conclusion=="skipped")' <<< "$runs" >/dev/null; then
      continue
    fi
    jobs=$(gh api --paginate --slurp "$repo/actions/runs/$id/jobs?per_page=100" | jq '[.[].jobs[]]')
    if ! jq -e 'length>0 and all(.[]; .status=="completed" and .conclusion=="skipped" and ((.steps//[])|length)==0)' <<< "$jobs" >/dev/null; then
      continue
    fi
    # Recheck that no artefact is attached, and the run is still skipped.
    gh api "$repo/actions/runs/$id" | jq -e '.status=="completed" and .conclusion=="skipped"' >/dev/null
    gh api "$repo/actions/runs/$id/artifacts" | jq -e '.total_count==0' >/dev/null
    gh api --method DELETE "$repo/actions/runs/$id" --silent
    echo "Deleted skipped run $id"
    deleted=$((deleted+1))
  done
fi
echo "{\"skippedRunsDeleted\":$deleted}"
if ! cache_pages=$(gh api --paginate --slurp "$repo/actions/caches?per_page=100"); then
  echo 'Cache inventory inaccessible; no cache deletion performed.'
  exit 1
fi
caches=$(jq '[.[].actions_caches[]]' <<< "$cache_pages")
jq '{caches:length,cacheBytes:([.[].size_in_bytes]|add//0)}' <<< "$caches"
cache_deleted=0
bytes=0
if [[ "$MODE" == prune-reviewed ]]; then
  # Never remove a cache while a different real workflow might be using it.
  active=$(gh api --paginate --slurp "$repo/actions/runs?per_page=100" | jq --argjson self "$GITHUB_RUN_ID" '[.[].workflow_runs[]|select(.id!=$self and .status!="completed")]|length')
  if [[ "$active" == 0 ]]; then
    cutoff=$(date -u -d '7 days ago' +%Y-%m-%dT%H:%M:%SZ)
    while IFS= read -r id; do
      [[ "$id" =~ ^[0-9]+$ ]]
      # Re-list the exact cache before deleting; stale access timestamp must still hold.
      current=$(gh api --paginate --slurp "$repo/actions/caches?per_page=100" | jq --argjson id "$id" '[.[].actions_caches[]|select(.id==$id)]')
      if ! jq -e --arg cutoff "$cutoff" 'length==1 and .[0].last_accessed_at<$cutoff' <<< "$current" >/dev/null; then
        continue
      fi
      size=$(jq -r '.[0].size_in_bytes' <<< "$current")
      gh api --method DELETE "$repo/actions/caches/$id" --silent
      cache_deleted=$((cache_deleted+1))
      bytes=$((bytes+size))
    done < <(jq -r --arg cutoff "$cutoff" '.[]|select(.last_accessed_at<$cutoff)|.id' <<< "$caches")
  else
    echo 'Other active runs detected; cache pruning deferred for safety.'
  fi
fi
echo "{\"cachesDeleted\":$cache_deleted,\"cacheBytesDeleted\":$bytes}"
gh api --paginate --slurp "$repo/actions/caches?per_page=100" | jq '[.[].actions_caches[]]|{remainingCaches:length,remainingCacheBytes:([.[].size_in_bytes]|add//0)}'
gh api --paginate --slurp "$repo/actions/runs?per_page=100" | jq '[.[].workflow_runs[]]|{remainingRuns:length}'
