output "alb_dns_name" {
  value = aws_lb.darca.dns_name
}

output "evidence_bucket" {
  value = aws_s3_bucket.evidence.bucket
}

output "worm_checkpoint_bucket" {
  value = aws_s3_bucket.worm_checkpoints.bucket
}

output "checkpoint_kms_key_id" {
  value = aws_kms_key.checkpoint_signer.key_id
}

output "sqs_queue_url" {
  value = aws_sqs_queue.jobs.url
}

output "rds_endpoint" {
  value = aws_db_instance.postgres.endpoint
}

output "cloudfront_https_url" {
  value = "https://${aws_cloudfront_distribution.darca.domain_name}"
}

output "waf_web_acl_arn" {
  value = aws_wafv2_web_acl.darca_alb.arn
}
