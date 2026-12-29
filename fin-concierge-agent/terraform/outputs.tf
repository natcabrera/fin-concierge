# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

output "service_url" {
  description = "The HTTPS invocation URL of the deployed FinConcierge Cloud Run service."
  value       = google_cloud_run_v2_service.agent_service.uri
}

output "service_name" {
  description = "The name of the deployed Cloud Run service."
  value       = google_cloud_run_v2_service.agent_service.name
}

output "service_account_email" {
  description = "The email address of the dedicated Cloud Run service account."
  value       = google_service_account.agent_sa.email
}

output "project_id" {
  description = "The Google Cloud Project ID hosting the deployment."
  value       = var.project_id
}

output "region" {
  description = "The Google Cloud Region where Cloud Run is deployed."
  value       = var.region
}

output "secret_manager_secret_id" {
  description = "The Secret Manager secret ID referenced by the Cloud Run container."
  value       = data.google_secret_manager_secret.api_key.secret_id
}
