mint v0
namespace opsdevcode.organization
extension opsdevcode.governance v1alpha1
target opsdevcode_org {
  kind github.organization
  config {
    organization "opsdevcode"
    selectors {
      repositories "org:*"
    }
    baseline {
      pull_request true
      non_fast_forward true
      deletion false
      required_approving_review_count 1
      bypass_actors {
      }
    }
    extensions {
    }
    exceptions {
    }
  }
}
automation as-governance-requirements-1 {
  owner "platform@opsdevcode.com"
  intent "Declare org-wide GitHub governance requirements for OpsDevCode without executing changes"
  use opsdevcode.governance.requirements v1alpha1
  apply opsdevcode_org
  evidence governance.requirements
  require authorization
  forbid mutation
  status active
}