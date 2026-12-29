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

variable "project_id" {
  description = "The Google Cloud Project ID where resources will be provisioned."
  type        = string
}

variable "region" {
  description = "The Google Cloud Region for Cloud Run and related services."
  type        = string
  default     = "us-east1"
}

variable "service_name" {
  description = "The name of the Cloud Run service."
  type        = string
  default     = "fin-concierge-agent"
}

variable "container_image" {
  description = "The container image URI to deploy on Cloud Run."
  type        = string
  default     = "us-east1-docker.pkg.dev/my-project/fin-concierge/agent:latest"
}

variable "container_port" {
  description = "The container port exposed by the FastAPI server."
  type        = number
  default     = 8080
}

variable "environment" {
  description = "Target deployment environment (e.g. dev, staging, prod)."
  type        = string
  default     = "dev"
}

variable "agent_name" {
  description = "The root ADK agent name as declared in agents-cli-manifest.yaml."
  type        = string
  default     = "fin_concierge_agent"
}

variable "cpu_limit" {
  description = "CPU allocated to each Cloud Run container instance."
  type        = string
  default     = "1"
}

variable "memory_limit" {
  description = "Memory allocated to each Cloud Run container instance."
  type        = string
  default     = "1Gi"
}

variable "min_instances" {
  description = "Minimum number of Cloud Run instances to keep warm."
  type        = number
  default     = 0
}

variable "max_instances" {
  description = "Maximum number of Cloud Run instances for autoscaling."
  type        = number
  default     = 10
}

variable "api_key_secret_id" {
  description = "The Secret Manager secret ID containing the Gemini API key or credentials."
  type        = string
  default     = "gemini-api-key"
}

variable "api_key_secret_version" {
  description = "The Secret Manager secret version to bind to the container environment."
  type        = string
  default     = "latest"
}

variable "allow_unauthenticated" {
  description = "Whether to allow unauthenticated public invocations of the Cloud Run service."
  type        = bool
  default     = false
}

variable "invoker_member" {
  description = "IAM member allowed to invoke Cloud Run when unauthenticated access is disabled."
  type        = string
  default     = "allAuthenticatedUsers"
}
