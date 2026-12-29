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

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.0.0, < 7.0.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# ---------------------------------------------------------------------------
# Dedicated Service Account for FinConcierge Agent
# ---------------------------------------------------------------------------

resource "google_service_account" "agent_sa" {
  account_id   = "${var.service_name}-sa"
  display_name = "FinConcierge Agent Service Account"
  description  = "Service account for the containerized FinConcierge Cloud Run service."
}

# IAM: Vertex AI User for Gemini model access
resource "google_project_iam_member" "vertex_ai_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

# IAM: Cloud Logging Writer for structured JSON logs
resource "google_project_iam_member" "logging_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

# IAM: Cloud Trace Agent for OpenTelemetry distributed tracing
resource "google_project_iam_member" "trace_agent" {
  project = var.project_id
  role    = "roles/cloudtrace.agent"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

# ---------------------------------------------------------------------------
# Secret Manager Reference & Accessor IAM Binding
# ---------------------------------------------------------------------------

data "google_secret_manager_secret" "api_key" {
  secret_id = var.api_key_secret_id
  project   = var.project_id
}

resource "google_secret_manager_secret_iam_member" "api_key_accessor" {
  project   = var.project_id
  secret_id = data.google_secret_manager_secret.api_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_sa.email}"
}

# ---------------------------------------------------------------------------
# Google Cloud Run v2 Service Definition
# ---------------------------------------------------------------------------

resource "google_cloud_run_v2_service" "agent_service" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.agent_sa.email

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = var.container_image

      ports {
        container_port = var.container_port
      }

      resources {
        limits = {
          cpu    = var.cpu_limit
          memory = var.memory_limit
        }
      }

      # Standard environment variables
      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }

      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }

      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }

      env {
        name  = "AGENT_NAME"
        value = var.agent_name
      }

      env {
        name  = "OTEL_TRACES_SAMPLER"
        value = "always_on"
      }

      # Secret Manager reference for API key
      env {
        name = "GEMINI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = data.google_secret_manager_secret.api_key.secret_id
            version = var.api_key_secret_version
          }
        }
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_iam_member.api_key_accessor,
    google_project_iam_member.vertex_ai_user,
    google_project_iam_member.logging_writer,
    google_project_iam_member.trace_agent,
  ]
}

# ---------------------------------------------------------------------------
# Cloud Run Invoker IAM Binding
# ---------------------------------------------------------------------------

resource "google_cloud_run_v2_service_iam_member" "invoker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.agent_service.name
  role     = "roles/run.invoker"
  member   = var.allow_unauthenticated ? "allUsers" : var.invoker_member
}
