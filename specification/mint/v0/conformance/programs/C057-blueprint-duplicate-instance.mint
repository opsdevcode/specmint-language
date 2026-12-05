mint v0
namespace example.bp
blueprint repo_identity {
  input owner string
  input name string
  target repo {
    kind repo.github
    config {
      owner owner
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
instance primary of repo_identity {
  owner "opsdevcode"
  name "specmint"
}
instance primary of repo_identity {
  owner "opsdevcode"
  name "specmint-language"
}
