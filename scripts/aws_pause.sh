#!/usr/bin/env bash
# Stop paying without destroying anything.
#
# RDS can be stopped for up to 7 days (AWS restarts it automatically after
# that), and App Runner can be paused. Both drop compute charges to zero while
# leaving every setting, the data and the URL intact.
#
#   make aws-pause     stop
#   make aws-resume    start again
set -uo pipefail

ACTION="${1:-pause}"
REGION="${AWS_REGION:-eu-central-1}"
PROJECT="${PROJECT_NAME:-ticketing}-${ENVIRONMENT:-dev}"
export AWS_PROFILE="${AWS_PROFILE:-personal}"

db=$(aws rds describe-db-instances --region "$REGION" \
  --query "DBInstances[?starts_with(DBInstanceIdentifier,\`$PROJECT\`)].DBInstanceIdentifier" --output text 2>/dev/null)
svc=$(aws apprunner list-services --region "$REGION" \
  --query "ServiceSummaryList[?starts_with(ServiceName,\`$PROJECT\`)].ServiceArn" --output text 2>/dev/null)

if [[ "$ACTION" == "pause" ]]; then
  [[ -n "$svc" ]] && { aws apprunner pause-service --region "$REGION" --service-arn "$svc" >/dev/null 2>&1 && echo "  app paused"; }
  [[ -n "$db"  ]] && { aws rds stop-db-instance --region "$REGION" --db-instance-identifier "$db" >/dev/null 2>&1 && echo "  database stopping (storage still bills, ~\$0.003/hour)"; }
  echo
  echo "  AWS restarts a stopped RDS instance automatically after 7 days."
  echo "  Use 'make aws-down' if you are finished with it."
else
  [[ -n "$db"  ]] && { aws rds start-db-instance --region "$REGION" --db-instance-identifier "$db" >/dev/null 2>&1 && echo "  database starting (a few minutes)"; }
  [[ -n "$svc" ]] && { aws apprunner resume-service --region "$REGION" --service-arn "$svc" >/dev/null 2>&1 && echo "  app resuming"; }
fi
[[ -z "$db$svc" ]] && echo "  Nothing deployed."
exit 0
