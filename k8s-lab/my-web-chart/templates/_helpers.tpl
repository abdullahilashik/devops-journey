{{- define "my-web-chart.fullname" -}}
{{- printf "%s-web" .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "my-web-chart.labels" -}}
app: {{ include "my-web-chart.fullname" . }}
{{- end -}}
