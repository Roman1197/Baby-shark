#!/usr/bin/env bash
#
# One-time Google Cloud setup for Baby Shark on Cloud Run. Run it in Google Cloud Shell
# (console.cloud.google.com → the >_ icon), in the same project as Firebase:
#
#   bash gcp-setup.sh YOUR_PROJECT_ID [REGION]
#
# It enables the APIs, creates two service accounts and prints the deploy key for GitHub:
#   babyshark-run       what the API, worker and migrations run as. Can send FCM pushes and start the worker job.
#   github-deployer     what GitHub Actions uses to deploy. Can manage Cloud Run, the image registry and the scheduler.
# Safe to run again. It does not touch any other service in the project.
set -euo pipefail

PROJECT="${1:?usage: bash gcp-setup.sh PROJECT_ID [REGION]}"
REGION="${2:-europe-west3}"
RUN_SA="babyshark-run@$PROJECT.iam.gserviceaccount.com"
DEPLOY_SA="github-deployer@$PROJECT.iam.gserviceaccount.com"

gcloud config set project "$PROJECT" > /dev/null
echo "▶ Project $PROJECT, region $REGION"

echo "• Enabling APIs (Cloud Run, Artifact Registry, Cloud Scheduler, IAM, FCM, Firestore, Secret Manager)"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudscheduler.googleapis.com \
  iam.googleapis.com iamcredentials.googleapis.com fcm.googleapis.com firestore.googleapis.com \
  secretmanager.googleapis.com firebasehosting.googleapis.com

make_sa() {
  gcloud iam service-accounts describe "$1@$PROJECT.iam.gserviceaccount.com" > /dev/null 2>&1 \
    || gcloud iam service-accounts create "$1" --display-name "$2"
}
grant() {
  gcloud projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:$1" --role "$2" --condition None > /dev/null
  echo "  $1 ← $2"
}

echo "• Service accounts"
make_sa babyshark-run "Baby Shark runtime (API, worker, migrations)"
make_sa github-deployer "GitHub Actions deploy for Baby Shark"

echo "• Roles"
grant "$RUN_SA" roles/firebasecloudmessaging.admin   # send pushes (BS_FIREBASE_USE_ADC=true)
grant "$RUN_SA" roles/run.invoker                    # Cloud Scheduler starts the worker job as this account
grant "$RUN_SA" roles/datastore.user                 # read and write Firestore (the database)
grant "$DEPLOY_SA" roles/run.admin
grant "$DEPLOY_SA" roles/artifactregistry.admin
grant "$DEPLOY_SA" roles/cloudscheduler.admin
grant "$DEPLOY_SA" roles/secretmanager.admin         # keeps the app settings (secret babyshark-env)
grant "$DEPLOY_SA" roles/datastore.user              # the one-time data copy from the old server
grant "$DEPLOY_SA" roles/firebasehosting.admin       # the custom addresses in front of Cloud Run
echo "• Firestore database ($REGION) with its indexes and a daily backup kept 7 days"
gcloud firestore databases describe --database="(default)" > /dev/null 2>&1 \
  || gcloud firestore databases create --location="$REGION" --type=firestore-native
index() {
  gcloud firestore indexes composite create --collection-group="$1" --query-scope=COLLECTION \
    --field-config="field-path=$2,order=ascending" --field-config="field-path=$3,order=ascending" \
    --async > /dev/null 2>&1 || true   # already there
}
index care_logs baby_id started_at
index baby_exercise_completions baby_id completed_at
index subscription_states status expires_at
gcloud firestore backups schedules list --database="(default)" 2>/dev/null | grep -q retention \
  || gcloud firestore backups schedules create --database="(default)" --recurrence=daily --retention=7d > /dev/null
gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" \
  --member "serviceAccount:$DEPLOY_SA" --role roles/iam.serviceAccountUser > /dev/null
echo "  $DEPLOY_SA may deploy as $RUN_SA"

echo "• Deploy key for GitHub"
KEY_FILE="$(mktemp)"
if gcloud iam service-accounts keys create "$KEY_FILE" --iam-account "$DEPLOY_SA" > /dev/null 2>&1; then
  echo
  echo "Copy EVERYTHING between the lines into the GitHub secret GCP_SA_KEY, then clear this screen (clear):"
  echo "------------------------------------------------------------------------"
  cat "$KEY_FILE"
  echo "------------------------------------------------------------------------"
  rm -f "$KEY_FILE"
else
  rm -f "$KEY_FILE"
  echo "Key creation was refused (an organization policy blocks service-account keys)."
  echo "Tell Claude: the deploy can use Workload Identity Federation instead, with no key."
fi

echo
echo "✅ Done. Next: GitHub variables GCP_PROJECT_ID=$PROJECT and GCP_REGION=$REGION (docs/DEPLOY_CLOUDRUN.md, step 4)."
