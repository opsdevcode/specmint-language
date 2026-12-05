mint v0
namespace example.repos
import example.gov as gov
instance specmint of gov.governed_repo {
  name "specmint"
  visibility "public"
}
instance specmint-language of gov.governed_repo {
  name "specmint-language"
  visibility "public"
}
instance specmint-platform of gov.governed_repo {
  name "specmint-platform"
}
