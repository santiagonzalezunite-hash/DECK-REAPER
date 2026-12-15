#!/usr/bin/env sh
set -eu

STACK_NAME="${STACK_NAME:-deck-remote-ai}"
TEMPLATE_FILE="${TEMPLATE_FILE:-infrastructure/aws/deployment/app-runner.yaml}"
AWS_PROFILE="${AWS_PROFILE:-deck-reaper}"
AWS_REGION="${AWS_REGION:-us-east-1}"

if ! command -v aws >/dev/null 2>&1; then
  echo "AWS CLI no está instalado." >&2
  exit 2
fi

IDENTITY_ARN=$(AWS_PROFILE="$AWS_PROFILE" AWS_REGION="$AWS_REGION" \
  aws sts get-caller-identity --region "$AWS_REGION" --query Arn --output text)

case "$IDENTITY_ARN" in
  arn:aws:sts::*:assumed-role/*)
    ;;
  *)
    echo "Refusing deployment: use an assumed non-root IAM deployment role." >&2
    exit 3
    ;;
esac

aws cloudformation deploy \
  --profile "$AWS_PROFILE" \
  --region "$AWS_REGION" \
  --stack-name "$STACK_NAME" \
  --template-file "$TEMPLATE_FILE" \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides "$@"
