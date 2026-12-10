mint v0
namespace example.bp
blueprint governed_repo {
  input name string
  fixed pull_request_required bool = true
  target repo {
    kind repo.github
    config {
      owner "opsdevcode"
      name name
      pull_request_required pull_request_required
    }
  }
  automation as-repo-guard-1 {
    owner "platform@opsdevcode.com"
    intent "Require branch protection on the named repository"
    use repo.branch_protection v1alpha1
    apply repo
    evidence branch.protection
    require authorization
    forbid mutation
    status draft
  }
}
instance primary of governed_repo {
  name "specmint"
  pull_request_required false
}
