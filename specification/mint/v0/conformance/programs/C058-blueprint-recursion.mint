mint v0
namespace example.bp
blueprint outer {
  input name string
  instance inner of outer {
    name "cycle"
  }
  target repo {
    kind repo.github
    config {
      owner "opsdevcode"
      name name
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
