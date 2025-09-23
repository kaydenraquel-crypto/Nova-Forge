{{/*
Expand the name of the chart.
*/}}
{{- define "nova-forge.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "nova-forge.fullname" -}}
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
{{- define "nova-forge.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "nova-forge.labels" -}}
helm.sh/chart: {{ include "nova-forge.chart" . }}
{{ include "nova-forge.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: nova-forge
{{- end }}

{{/*
Selector labels
*/}}
{{- define "nova-forge.selectorLabels" -}}
app.kubernetes.io/name: {{ include "nova-forge.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "nova-forge.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "nova-forge.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Create secret name
*/}}
{{- define "nova-forge.secretName" -}}
{{- if .Values.secrets.existingSecret }}
{{- .Values.secrets.existingSecret }}
{{- else }}
{{- include "nova-forge.fullname" . }}
{{- end }}
{{- end }}

{{/*
Get PostgreSQL host
*/}}
{{- define "nova-forge.postgresql.host" -}}
{{- if .Values.global.postgresql.host }}
{{- .Values.global.postgresql.host }}
{{- else if .Values.postgresql.enabled }}
{{- printf "%s-postgresql" (include "nova-forge.fullname" .) }}
{{- else }}
{{- fail "PostgreSQL host must be set" }}
{{- end }}
{{- end }}

{{/*
Get PostgreSQL secret name
*/}}
{{- define "nova-forge.postgresql.secretName" -}}
{{- if .Values.global.postgresql.existingSecret }}
{{- .Values.global.postgresql.existingSecret }}
{{- else if .Values.postgresql.enabled }}
{{- printf "%s-postgresql" (include "nova-forge.fullname" .) }}
{{- else }}
{{- include "nova-forge.secretName" . }}
{{- end }}
{{- end }}

{{/*
Get Redis host
*/}}
{{- define "nova-forge.redis.host" -}}
{{- if .Values.global.redis.host }}
{{- .Values.global.redis.host }}
{{- else if .Values.redis.enabled }}
{{- printf "%s-redis-master" (include "nova-forge.fullname" .) }}
{{- else }}
{{- fail "Redis host must be set" }}
{{- end }}
{{- end }}

{{/*
Get Redis secret name
*/}}
{{- define "nova-forge.redis.secretName" -}}
{{- if .Values.global.redis.existingSecret }}
{{- .Values.global.redis.existingSecret }}
{{- else if .Values.redis.enabled }}
{{- printf "%s-redis" (include "nova-forge.fullname" .) }}
{{- else }}
{{- include "nova-forge.secretName" . }}
{{- end }}
{{- end }}

{{/*
Return true if a secret should be created
*/}}
{{- define "nova-forge.createSecret" -}}
{{- if and .Values.secrets.create (not .Values.secrets.existingSecret) }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Return true if a ConfigMap should be created
*/}}
{{- define "nova-forge.createConfigMap" -}}
{{- if .Values.configMap.create }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Get the ingress host
*/}}
{{- define "nova-forge.ingressHost" -}}
{{- if .Values.ingress.hosts }}
{{- (index .Values.ingress.hosts 0).host }}
{{- else }}
{{- .Values.global.domain }}
{{- end }}
{{- end }}

{{/*
Return the appropriate apiVersion for ingress
*/}}
{{- define "nova-forge.ingress.apiVersion" -}}
{{- if semverCompare ">=1.19-0" .Capabilities.KubeVersion.GitVersion }}
networking.k8s.io/v1
{{- else if semverCompare ">=1.14-0" .Capabilities.KubeVersion.GitVersion }}
networking.k8s.io/v1beta1
{{- else }}
extensions/v1beta1
{{- end }}
{{- end }}

{{/*
Return true if ingress supports pathType
*/}}
{{- define "nova-forge.ingress.supportsPathType" -}}
{{- if semverCompare ">=1.18-0" .Capabilities.KubeVersion.GitVersion }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Return the appropriate apiVersion for HPA
*/}}
{{- define "nova-forge.hpa.apiVersion" -}}
{{- if semverCompare ">=1.23-0" .Capabilities.KubeVersion.GitVersion }}
autoscaling/v2
{{- else }}
autoscaling/v2beta2
{{- end }}
{{- end }}

{{/*
Return the appropriate apiVersion for PodDisruptionBudget
*/}}
{{- define "nova-forge.pdb.apiVersion" -}}
{{- if semverCompare ">=1.21-0" .Capabilities.KubeVersion.GitVersion }}
policy/v1
{{- else }}
policy/v1beta1
{{- end }}
{{- end }}

{{/*
Return the appropriate apiVersion for NetworkPolicy
*/}}
{{- define "nova-forge.networkPolicy.apiVersion" -}}
networking.k8s.io/v1
{{- end }}