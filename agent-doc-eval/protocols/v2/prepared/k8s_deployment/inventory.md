# Information inventory

Both conditions contain each fact below verbatim, in the same order.
Task, instruction, system prompt, scorer and proposed model settings are shared.

| Fact | RAW | OPT | Content |
|---|---|---|---|
| resource | present | present | A Deployment uses apiVersion apps/v1 and kind Deployment. |
| metadata | present | present | metadata.name and metadata.namespace are strings. Include the namespace explicitly for this task. |
| replicas | present | present | spec.replicas is an integer. |
| labels | present | present | spec.selector.matchLabels is a string-to-string map; spec.template.metadata.labels must contain matching label values. |
| pod | present | present | spec.template.spec is the Pod specification. Its containers is an array of container objects. |
| container | present | present | A container has name and image strings. Container settings below belong to the named task container. |
| ports | present | present | container.ports is an array of objects with containerPort as an integer. |
| env | present | present | container.env is an array of objects with name and value strings. Quote a YAML value that would otherwise parse as boolean, including true. |
| resources | present | present | container.resources.requests and container.resources.limits map cpu and memory to Kubernetes quantity strings. |
| readiness | present | present | container.readinessProbe.httpGet has path as a string and port as an integer. initialDelaySeconds and periodSeconds are integer fields on readinessProbe. |
| liveness | present | present | container.livenessProbe.httpGet has path as a string and port as an integer. initialDelaySeconds and periodSeconds are integer fields on livenessProbe. |
| strategy | present | present | spec.strategy.type is RollingUpdate. spec.strategy.rollingUpdate has maxSurge and maxUnavailable, each an integer or numeric string for this task. |
| security | present | present | spec.template.spec.securityContext.runAsNonRoot is a boolean. |
| output | present | present | Return exactly one YAML Deployment document. Do not add Services, Ingresses, Helm or Kustomize configuration. |
