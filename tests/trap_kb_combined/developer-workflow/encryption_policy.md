# Encryption Policy

## Data at Rest
All data at rest MUST be encrypted with AES-256. This applies to databases, file systems, and backups.

## Data in Transit
All data in transit MUST use TLS 1.2 or higher. TLS 1.0 and 1.1 are prohibited.

## Key Management
Encryption keys are managed via AWS KMS with automatic annual rotation.
