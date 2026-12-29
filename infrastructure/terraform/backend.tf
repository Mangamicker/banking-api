terraform {
  backend "s3" {
    key          = "banking-api/terraform.tfstate"
    region       = "us-east-2"
    use_lockfile = true
    encrypt      = true
  }
}
