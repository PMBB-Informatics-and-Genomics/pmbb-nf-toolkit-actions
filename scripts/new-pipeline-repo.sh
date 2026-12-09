#!/usr/bin/env bash
# Create and configure a private pipeline repo; optionally scaffold a local checkout.
# Usage: new-pipeline-repo.sh <short-name> [--next] [--scaffold <dir>]
set -euo pipefail
ORG=PMBB-Informatics-and-Genomics
SECRETS=~/.config/pmbb-nftk
usage="usage: new-pipeline-repo.sh <short-name> [--next] [--scaffold <dir>]"
case ${1:-} in ""|-h|--help) echo "$usage" >&2; exit 2 ;; esac
short=$1; shift
# Dots are allowed for legacy names like plink-2.0-gwas (also a valid Docker Hub image name).
if ! [[ $short =~ ^[a-z0-9]+([.-][a-z0-9]+)*$ ]]; then
  echo "invalid short name '$short' (allowed: lowercase letters and digits, joined by single '.' or '-')" >&2; exit 2
fi
repo="pmbb-nf-toolkit-$short"; scaffold=""
while [ $# -gt 0 ]; do
  case $1 in
    --next) repo="$repo-next" ;;
    --scaffold)
      [ $# -ge 2 ] || { echo "--scaffold needs a directory" >&2; echo "$usage" >&2; exit 2; }
      scaffold=$2; shift ;;
    -h|--help) echo "$usage" >&2; exit 2 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac; shift
done
if [ -n "$scaffold" ] && [ -e "$scaffold" ]; then
  echo "scaffold directory '$scaffold' already exists" >&2; exit 2
fi
here=$(cd "$(dirname "$0")/.." && pwd)

# Preflight: fail before creating anything on GitHub.
gh auth status >/dev/null 2>&1 || { echo "error: gh is not authenticated (run: gh auth login)" >&2; exit 1; }
[ -s "$SECRETS/dockerhub_token" ] || { echo "error: missing or empty $SECRETS/dockerhub_token" >&2; exit 1; }

if gh repo view "$ORG/$repo" >/dev/null 2>&1; then
  echo "$ORG/$repo already exists; skipping create and applying remaining steps."
else
  gh repo create "$ORG/$repo" --private --disable-wiki --description "PMBB nf-toolkit: $short"
fi
gh repo edit "$ORG/$repo" --add-topic pmbb-nf-toolkit --enable-squash-merge \
  --enable-merge-commit=false --enable-rebase-merge=false --delete-branch-on-merge
gh api -X PATCH "repos/$ORG/$repo" -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=PR_BODY >/dev/null
gh api -X PUT "repos/$ORG/$repo/actions/permissions/workflow" \
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true >/dev/null
for l in breaking:d73a4a feature:0e8a16 needs-judgement:fbca04 extended-tests:5319e7 lpc-failure:b60205; do
  gh label create "${l%%:*}" --color "${l##*:}" -R "$ORG/$repo" --force
done
gh secret set DOCKERHUB_USERNAME -R "$ORG/$repo" --body pennbiobank
gh secret set DOCKERHUB_TOKEN -R "$ORG/$repo" < "$SECRETS/dockerhub_token"
if [ -s "$SECRETS/anthropic_key" ]; then   # optional: AI review stays a no-op without it
  gh secret set ANTHROPIC_API_KEY -R "$ORG/$repo" < "$SECRETS/anthropic_key"
fi

if [ -n "$scaffold" ]; then
  gh repo clone "$ORG/$repo" "$scaffold"
  cp -rn "$here/templates/pipeline/." "$scaffold/"
  grep -rl "__NAME__\|__REPO__" "$scaffold" --exclude-dir=.git | xargs sed -i "s|__REPO__|pmbb-nf-toolkit-$short|g; s|__NAME__|$short|g"
fi
echo "Created $ORG/$repo."
echo "REMINDER: add $repo to the fine-grained PATs nftk-lpc and nftk-site-ci (GitHub → Settings → Developer settings)."
