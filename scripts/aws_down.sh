#!/usr/bin/env bash
# Destroy the dev environment, then check that nothing chargeable survived.
#
# "terraform destroy succeeded" and "nothing is billing" are different claims.
# Resources created outside Terraform — RDS snapshots, ECR images, orphaned
# ENIs — outlive a destroy and keep charging. This verifies rather than
# assumes (RULES.md D8).
#
#   make aws-down          asks first
#   make aws-down YES=1    skips the prompt
#
# The bootstrap layer is untouched: it costs nothing and is what makes a
# rebuild one command.

set -uo pipefail
cd "$(dirname "$0")/.."

ENV_DIR="infra/aws/envs/dev"
PROFILE="${AWS_PROFILE:-personal}"
REGION="${AWS_REGION:-eu-central-1}"
PROJECT="${PROJECT_NAME:-ticketing}-${ENVIRONMENT:-dev}"

export AWS_PROFILE="$PROFILE"

if [[ ! -d "$ENV_DIR/.terraform" ]]; then
  echo "No initialised Terraform in $ENV_DIR — nothing to destroy."
  exit 0
fi

echo "About to destroy the '$PROJECT' environment in $REGION."
echo

# Show what goes, before asking. Never destroy on inference (RULES.md D2).
( cd "$ENV_DIR" && terraform plan -destroy -no-color -input=false 2>/dev/null \
    | grep -E "^  # aws_" | sed 's/ will be destroyed//; s/^  # /  - /' ) || true

echo
if [[ "${YES:-0}" != "1" ]]; then
  read -r -p "Type 'destroy' to confirm: " reply
  [[ "$reply" == "destroy" ]] || { echo "Cancelled — nothing changed."; exit 1; }
fi

echo
echo "Destroying…"
( cd "$ENV_DIR" && terraform destroy -auto-approve -no-color -input=false ) | tail -5
destroy_status=$?

# App Runner creates its own log groups, named with the service ID, so
# Terraform never knows about them and `destroy` leaves them behind. They are
# tiny, but they accumulate a fresh pair on every rebuild and default to
# never expiring.
orphans=$(aws logs describe-log-groups --region "$REGION" \
  --log-group-name-prefix "/aws/apprunner/$PROJECT" \
  --query 'logGroups[].logGroupName' --output text 2>/dev/null)
if [[ -n "$orphans" ]]; then
  echo
  echo "Removing log groups App Runner created outside Terraform:"
  for lg in $orphans; do
    aws logs delete-log-group --region "$REGION" --log-group-name "$lg" 2>/dev/null \
      && echo "  removed $lg"
  done
fi

echo
echo "─── Checking for anything still billable ───────────────────────────────"

leftovers=0
report() { printf '  %-22s %s\n' "$1" "$2"; }
flag() { printf '  \033[31m%-22s %s\033[0m\n' "$1" "$2"; leftovers=$((leftovers+1)); }

count() { local n; n=$(eval "$1" 2>/dev/null | wc -w | tr -d ' '); echo "${n:-0}"; }

n=$(count "aws rds describe-db-instances --region $REGION --query 'DBInstances[?starts_with(DBInstanceIdentifier,\`$PROJECT\`)].DBInstanceIdentifier' --output text")
[[ "$n" == "0" ]] && report "RDS instances" "none" || flag "RDS instances" "$n still running"

n=$(count "aws rds describe-db-snapshots --region $REGION --snapshot-type manual --query 'DBSnapshots[?starts_with(DBSnapshotIdentifier,\`$PROJECT\`)].DBSnapshotIdentifier' --output text")
[[ "$n" == "0" ]] && report "RDS snapshots" "none" || flag "RDS snapshots" "$n (these bill for storage)"

n=$(count "aws apprunner list-services --region $REGION --query 'ServiceSummaryList[?starts_with(ServiceName,\`$PROJECT\`)].ServiceName' --output text")
[[ "$n" == "0" ]] && report "App Runner" "none" || flag "App Runner" "$n still running"

n=$(count "aws ec2 describe-nat-gateways --region $REGION --filter Name=state,Values=available --query 'NatGateways[].NatGatewayId' --output text")
[[ "$n" == "0" ]] && report "NAT gateways" "none" || flag "NAT gateways" "$n (~\$32/month each)"

n=$(count "aws ec2 describe-addresses --region $REGION --query 'Addresses[?AssociationId==null].AllocationId' --output text")
[[ "$n" == "0" ]] && report "Unattached EIPs" "none" || flag "Unattached EIPs" "$n (billed hourly)"

n=$(count "aws ecr describe-repositories --region $REGION --query 'repositories[?starts_with(repositoryName,\`$PROJECT\`)].repositoryName' --output text")
[[ "$n" == "0" ]] && report "ECR repositories" "none" || flag "ECR repositories" "$n (images bill per GB)"

n=$(count "aws logs describe-log-groups --region $REGION --log-group-name-prefix /aws/apprunner/$PROJECT --query 'logGroups[].logGroupName' --output text")
[[ "$n" == "0" ]] && report "Log groups" "none" || flag "Log groups" "$n"

buckets=$(aws s3api list-buckets --query "Buckets[?starts_with(Name,\`$PROJECT-attachments\`)].Name" --output text 2>/dev/null)
[[ -z "$buckets" ]] && report "Attachment buckets" "none" || flag "Attachment buckets" "$buckets"

# The state bucket is meant to survive — say so, so it isn't mistaken for a leak.
state=$(aws s3api list-buckets --query "Buckets[?starts_with(Name,\`$PROJECT-tfstate\`)].Name" --output text 2>/dev/null)
[[ -n "$state" ]] && report "State bucket" "$state (kept on purpose, ~\$0)"

echo
if (( leftovers > 0 )); then
  echo "⚠  $leftovers thing(s) above still exist and may bill. Check them."
  exit 1
fi

echo "Nothing chargeable remains. Bootstrap is intact — rebuild with 'make aws-up'."
exit $destroy_status
