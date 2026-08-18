#!/usr/bin/env bash
# What is running right now, and roughly what it costs.
#
# Read-only. Answers the question you actually have after a few days away:
# "did I leave something on?"
#
#   make aws-status

set -uo pipefail

PROFILE="${AWS_PROFILE:-personal}"
REGION="${AWS_REGION:-eu-central-1}"
PROJECT="${PROJECT_NAME:-ticketing}-${ENVIRONMENT:-dev}"
export AWS_PROFILE="$PROFILE"

hourly=0

echo
echo "$PROJECT in $REGION"
echo

db=$(aws rds describe-db-instances --region "$REGION" \
  --query "DBInstances[?starts_with(DBInstanceIdentifier,\`$PROJECT\`)].[DBInstanceIdentifier,DBInstanceStatus,DBInstanceClass]" \
  --output text 2>/dev/null)
if [[ -z "$db" ]]; then
  printf '  %-14s %s\n' "database" "not deployed"
else
  while read -r id status class; do
    printf '  %-14s %s (%s)\n' "database" "$status" "$class"
    [[ "$status" == "available" ]] && hourly=$(echo "$hourly + 0.018" | bc)
    [[ "$status" == "stopped" ]] && printf '  %-14s %s\n' "" "stopped — storage only, restarts automatically after 7 days"
  done <<< "$db"
fi

svc=$(aws apprunner list-services --region "$REGION" \
  --query "ServiceSummaryList[?starts_with(ServiceName,\`$PROJECT\`)].[ServiceName,Status,ServiceUrl]" \
  --output text 2>/dev/null)
if [[ -z "$svc" ]]; then
  printf '  %-14s %s\n' "app" "not deployed"
else
  while read -r name status url; do
    printf '  %-14s %s\n' "app" "$status"
    [[ "$status" == "RUNNING" ]] && { printf '  %-14s https://%s\n' "" "$url"; hourly=$(echo "$hourly + 0.025" | bc); }
    [[ "$status" == "PAUSED" ]] && printf '  %-14s %s\n' "" "paused — no compute charge"
  done <<< "$svc"
fi

# The expensive mistakes, checked every time.
for check in \
  "nat:aws ec2 describe-nat-gateways --region $REGION --filter Name=state,Values=available --query 'NatGateways[].NatGatewayId' --output text:0.045:NAT gateway" \
  "eip:aws ec2 describe-addresses --region $REGION --query 'Addresses[?AssociationId==null].AllocationId' --output text:0.005:unattached EIP"
do
  IFS=: read -r _ cmd rate label <<< "$check"
  found=$(eval "$cmd" 2>/dev/null | wc -w | tr -d ' ')
  if [[ "${found:-0}" != "0" ]]; then
    printf '  \033[31m%-14s %s x%s — unexpected, this design uses none\033[0m\n' "warning" "$label" "$found"
    hourly=$(echo "$hourly + $rate * $found" | bc)
  fi
done

echo
if (( $(echo "$hourly > 0" | bc -l) )); then
  daily=$(echo "$hourly * 24" | bc)
  printf '  ~$%.3f/hour  (~$%.2f/day if left running)\n' "$hourly" "$daily"
  echo "  make aws-pause  stops compute charges, keeps everything configured"
  echo "  make aws-down   destroys it entirely"
else
  echo "  Nothing running. Cost: \$0."
fi

echo
echo "  Month to date:"
aws ce get-cost-and-usage \
  --time-period Start="$(date -u +%Y-%m-01)",End="$(date -u -v+1d +%Y-%m-%d 2>/dev/null || date -u -d '+1 day' +%Y-%m-%d)" \
  --granularity MONTHLY --metrics UnblendedCost \
  --query 'ResultsByTime[0].Total.UnblendedCost.[Amount,Unit]' --output text 2>/dev/null \
  | awk '{printf "  $%.2f %s (whole account)\n", $1, $2}' \
  || echo "  (Cost Explorer not available — check the console)"
