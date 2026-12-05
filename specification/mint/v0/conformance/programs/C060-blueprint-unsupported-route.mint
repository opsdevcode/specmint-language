mint v0
namespace example.bp
blueprint workload_guard {
  target workload {
    kind k8s.workload
    config {
      name "compiler"
      namespace "specmint"
    }
  }
  automation as-repo-guard-1 {
    owner "platform@opsdevcode.com"
    intent "Refuse an unsupported capability for the expanded target"
    use repo.branch_protection v1alpha1
    apply workload
    evidence branch.protection
    require authorization
    forbid mutation
    status draft
  }
}
instance app of workload_guard {
}
