{{- define "chem.name" -}}
{{- .Release.Name | trunc 48 | trimSuffix "-" -}}
{{- end -}}
{{- define "chem.selector" -}}
app.kubernetes.io/name: chem-serve
app.kubernetes.io/instance: {{ .Release.Name | quote }}
{{- end -}}
