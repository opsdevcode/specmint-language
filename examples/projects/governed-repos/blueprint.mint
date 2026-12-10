mint v0
namespace example.gov
blueprint governed_repo {
  input name string
  input owner string = "opsdevcode"
  input visibility string = "private"
  fixed pull_request_required bool = true
  target repo {
    kind repo.github
    config {
      owner owner
      name name
      visibility visibility
      default_branch "main"
      delete_branch_on_merge true
      pull_request_required pull_request_required
      required_approving_review_count 1
      require_conversation_resolution true
      required_checks { quality true test true }
      secret_scanning true
      push_protection true
      dependency_alerts true
    }
  }
  automation as-repo-guard-1 {
    owner "platform@opsdevcode.com"
    intent "Govern a GitHub repository from a shared Mint blueprint"
    use repo.branch_protection v1alpha1
    capabilities repo.settings v1alpha1, repo.security v1alpha1
    apply repo
    evidence branch.protection
    require authorization
    forbid mutation
    status draft
  }
}
