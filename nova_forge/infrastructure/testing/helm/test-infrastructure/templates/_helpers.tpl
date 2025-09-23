{{/*
Expand the name of the chart.
*/}}
{{- define "test-infrastructure.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "test-infrastructure.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "test-infrastructure.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "test-infrastructure.labels" -}}
helm.sh/chart: {{ include "test-infrastructure.chart" . }}
{{ include "test-infrastructure.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "test-infrastructure.selectorLabels" -}}
app.kubernetes.io/name: {{ include "test-infrastructure.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account for test executor
*/}}
{{- define "test-infrastructure.testExecutor.serviceAccountName" -}}
{{- if .Values.testExecutor.serviceAccount.create }}
{{- default (printf "%s-test-executor" (include "test-infrastructure.fullname" .)) .Values.testExecutor.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.testExecutor.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Create the name of the service account for test environment manager
*/}}
{{- define "test-infrastructure.testEnvironmentManager.serviceAccountName" -}}
{{- if .Values.testEnvironmentManager.serviceAccount.create }}
{{- default (printf "%s-test-env-manager" (include "test-infrastructure.fullname" .)) .Values.testEnvironmentManager.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.testEnvironmentManager.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Test Executor labels
*/}}
{{- define "test-infrastructure.testExecutor.labels" -}}
{{ include "test-infrastructure.labels" . }}
app.kubernetes.io/component: test-executor
{{- end }}

{{/*
Test Executor selector labels
*/}}
{{- define "test-infrastructure.testExecutor.selectorLabels" -}}
{{ include "test-infrastructure.selectorLabels" . }}
app.kubernetes.io/component: test-executor
{{- end }}

{{/*
Test Environment Manager labels
*/}}
{{- define "test-infrastructure.testEnvironmentManager.labels" -}}
{{ include "test-infrastructure.labels" . }}
app.kubernetes.io/component: test-environment-manager
{{- end }}

{{/*
Test Environment Manager selector labels
*/}}
{{- define "test-infrastructure.testEnvironmentManager.selectorLabels" -}}
{{ include "test-infrastructure.selectorLabels" . }}
app.kubernetes.io/component: test-environment-manager
{{- end }}

{{/*
Create image name for test executor
*/}}
{{- define "test-infrastructure.testExecutor.image" -}}
{{- if .Values.global.imageRegistry }}
{{- printf "%s/%s:%s" .Values.global.imageRegistry .Values.testExecutor.image.repository (.Values.testExecutor.image.tag | default .Chart.AppVersion) }}
{{- else }}
{{- printf "%s/%s:%s" .Values.testExecutor.image.registry .Values.testExecutor.image.repository (.Values.testExecutor.image.tag | default .Chart.AppVersion) }}
{{- end }}
{{- end }}

{{/*
Create image name for test environment manager
*/}}
{{- define "test-infrastructure.testEnvironmentManager.image" -}}
{{- if .Values.global.imageRegistry }}
{{- printf "%s/%s:%s" .Values.global.imageRegistry .Values.testEnvironmentManager.image.repository (.Values.testEnvironmentManager.image.tag | default .Chart.AppVersion) }}
{{- else }}
{{- printf "%s/%s:%s" .Values.testEnvironmentManager.image.registry .Values.testEnvironmentManager.image.repository (.Values.testEnvironmentManager.image.tag | default .Chart.AppVersion) }}
{{- end }}
{{- end }}

{{/*
Get storage class name
*/}}
{{- define "test-infrastructure.storageClassName" -}}
{{- if .Values.global.storageClass }}
{{- .Values.global.storageClass }}
{{- else }}
{{- .storageClassName | default "standard" }}
{{- end }}
{{- end }}