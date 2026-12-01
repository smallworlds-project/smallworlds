# Argo CD Applications

One Argo CD `Application` per component, plus a few raw resources (alert rules,
`AlertmanagerConfig`s, priority classes). The base root
(`../kustomization.yaml`) includes the ones every cluster gets; an overlay adds
the optional ones it selected. The `argocd.argoproj.io/sync-wave` annotation
decides the order.

Sync waves, the two shapes of Application (upstream chart or tenant directory)
and why `targetRevision` says `HEAD` here: [doc/gitops.md](../../../doc/gitops.md).
No cluster applies this file.
