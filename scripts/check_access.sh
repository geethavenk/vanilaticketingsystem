#!/usr/bin/env bash
# Read-only check of .env.access against the live CLI sessions.
#
# Creates nothing, changes nothing, costs nothing. It answers one question:
# does what you typed match the account you are actually logged into?
# Deploying to the wrong account is the mistake this exists to prevent
# (RULES.md S8).
#
#   make access-check

set -uo pipefail
cd "$(dirname "$0")/.."

FILE=".env.access"
ok=0; warn=0; bad=0

green() { printf '  \033[32m✓\033[0m %s\n' "$1"; ok=$((ok+1)); }
amber() { printf '  \033[33m—\033[0m %s\n' "$1"; warn=$((warn+1)); }
red()   { printf '  \033[31m✗\033[0m %s\n' "$1"; bad=$((bad+1)); }

if [[ ! -f "$FILE" ]]; then
  echo "No $FILE. Create it with:"
  echo "  cp .env.access.example $FILE"
  exit 1
fi

# Refuse to continue if the file looks like it holds a credential. Better to
# stop noisily than to let a secret sit in a file that a future change might
# start committing (RULES.md S2).
if grep -qiE '^[A-Z_]*(PASSWORD|SECRET|TOKEN|PRIVATE_KEY|ACCESS_KEY)[A-Z_]*=.+' "$FILE"; then
  red "$FILE contains something that looks like a credential."
  echo
  echo "  This file is for identifiers only. Remove the value, and rotate it"
  echo "  if it is real — deleting the line is not rotation (RULES.md S5)."
  exit 1
fi

set -a; . "./$FILE"; set +a

echo
echo "Project"
[[ -n "${PROJECT_NAME:-}" ]] && green "PROJECT_NAME    $PROJECT_NAME" || red "PROJECT_NAME is empty"
[[ -n "${ENVIRONMENT:-}" ]]  && green "ENVIRONMENT     $ENVIRONMENT"  || red "ENVIRONMENT is empty"
case "${PRIMARY_CLOUD:-}" in
  aws|azure|gcp) green "PRIMARY_CLOUD   $PRIMARY_CLOUD" ;;
  "")            red   "PRIMARY_CLOUD is empty — pick aws, azure or gcp" ;;
  *)             red   "PRIMARY_CLOUD '$PRIMARY_CLOUD' is not aws, azure or gcp" ;;
esac
if [[ "${IS_PRODUCTION:-false}" == "true" ]]; then
  amber "IS_PRODUCTION   true — backups, deletion protection and the SECURITY.md gaps all matter"
else
  green "IS_PRODUCTION   false (demo)"
fi
[[ -n "${ADMIN_EMAIL:-}" ]] && green "ADMIN_EMAIL     $ADMIN_EMAIL" \
  || amber "ADMIN_EMAIL is empty — needed to bootstrap the first admin"

echo
echo "GitHub"
if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  account=$(gh api user --jq .login 2>/dev/null)
  green "logged in as    $account"
  scopes=$(gh auth status 2>&1 | sed -n 's/.*Token scopes: //p')
  if [[ "$scopes" == *workflow* ]]; then
    green "scopes          $scopes"
  else
    red "scopes missing 'workflow' — pushes touching .github/workflows will be rejected"
  fi
  if [[ -n "${GITHUB_REPO:-}" ]] && gh repo view "$GITHUB_REPO" >/dev/null 2>&1; then
    visibility=$(gh repo view "$GITHUB_REPO" --json visibility --jq .visibility)
    green "repo            $GITHUB_REPO ($visibility)"
  else
    red "cannot see repo '${GITHUB_REPO:-<empty>}'"
  fi
else
  red "not logged in — run: gh auth login"
fi

check_cloud() { [[ "${PRIMARY_CLOUD:-}" == "$1" ]] && echo required || echo optional; }

echo
echo "AWS ($(check_cloud aws))"
if command -v aws >/dev/null 2>&1; then
  # Honour AWS_PROFILE from the file — credentials often live in a named
  # profile rather than the default.
  aws_args=()
  [[ -n "${AWS_PROFILE:-}" ]] && aws_args=(--profile "$AWS_PROFILE")
  live=$(aws "${aws_args[@]}" sts get-caller-identity --query Account --output text 2>/dev/null)
  if [[ -z "$live" ]]; then
    amber "not logged in — run: aws configure sso"
  elif [[ -z "${AWS_ACCOUNT_ID:-}" ]]; then
    amber "logged into account $live, but AWS_ACCOUNT_ID is empty"
  elif [[ "$live" == "${AWS_ACCOUNT_ID}" ]]; then
    green "account         $live matches${AWS_PROFILE:+ (profile: $AWS_PROFILE)}"
    arn=$(aws "${aws_args[@]}" sts get-caller-identity --query Arn --output text 2>/dev/null)
    [[ "$arn" == *AdministratorAccess* ]] && \
      amber "you are AdministratorAccess — fine for setup, but the deploy role must be scoped (I5)"
  else
    red "MISMATCH: logged into $live, file says ${AWS_ACCOUNT_ID}"
  fi
  [[ -n "${AWS_REGION:-}" ]] && green "region          $AWS_REGION" || amber "AWS_REGION is empty"
else
  amber "aws CLI not installed"
fi

echo
echo "Azure ($(check_cloud azure))"
if command -v az >/dev/null 2>&1; then
  live=$(az account show --query id --output tsv 2>/dev/null)
  if [[ -z "$live" ]]; then
    amber "not logged in — run: az login"
  elif [[ -z "${AZURE_SUBSCRIPTION_ID:-}" ]]; then
    amber "logged into subscription $live, but AZURE_SUBSCRIPTION_ID is empty"
  elif [[ "$live" == "${AZURE_SUBSCRIPTION_ID}" ]]; then
    green "subscription    $live matches"
  else
    red "MISMATCH: logged into $live, file says ${AZURE_SUBSCRIPTION_ID}"
  fi
  [[ -n "${AZURE_LOCATION:-}" ]] && green "location        $AZURE_LOCATION" || amber "AZURE_LOCATION is empty"
else
  amber "az CLI not installed"
fi

echo
echo "GCP ($(check_cloud gcp))"
if command -v gcloud >/dev/null 2>&1; then
  live=$(gcloud config get-value project 2>/dev/null | grep -v '^(unset)$')
  if [[ -z "$live" ]]; then
    amber "no project set — run: gcloud auth login && gcloud config set project <id>"
  elif [[ -z "${GCP_PROJECT_ID:-}" ]]; then
    amber "active project $live, but GCP_PROJECT_ID is empty"
  elif [[ "$live" == "${GCP_PROJECT_ID}" ]]; then
    green "project         $live matches"
  else
    red "MISMATCH: active project $live, file says ${GCP_PROJECT_ID}"
  fi
  [[ -n "${GCP_REGION:-}" ]] && green "region          $GCP_REGION" || amber "GCP_REGION is empty"
  [[ -n "${GCP_BILLING_ACCOUNT:-}" ]] && green "billing         set" \
    || amber "GCP_BILLING_ACCOUNT is empty — Cloud SQL needs billing linked"
else
  amber "gcloud CLI not installed"
fi

echo
printf '%s ok, %s to do, %s problem(s)\n' "$ok" "$warn" "$bad"
if (( bad > 0 )); then
  echo "Fix the ✗ lines before anything is provisioned."
  exit 1
fi
echo "Nothing here created or changed anything."
