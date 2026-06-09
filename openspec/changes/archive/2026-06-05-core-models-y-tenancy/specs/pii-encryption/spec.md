## ADDED Requirements

### Requirement: AES-256 encryption utility for PII at rest

The system SHALL provide an encryption utility that encrypts and decrypts PII values at rest using AES-256 in an authenticated (GCM) mode, keyed by the application `ENCRYPTION_KEY`. Encryption SHALL produce a value safe to store in a text column, and decryption SHALL recover the exact original plaintext.

#### Scenario: Encrypt-decrypt round-trip

- **WHEN** a plaintext PII value is encrypted and then decrypted
- **THEN** the decrypted value is byte-for-byte equal to the original plaintext

#### Scenario: Ciphertext differs from plaintext

- **WHEN** a plaintext PII value is encrypted
- **THEN** the resulting ciphertext is not equal to the plaintext and is not human-readable

### Requirement: Non-deterministic encryption with a random nonce

Each encryption operation SHALL use a fresh random nonce, so encrypting the same plaintext twice produces different ciphertexts.

#### Scenario: Same plaintext yields different ciphertexts

- **WHEN** the same plaintext is encrypted two separate times
- **THEN** the two ciphertexts are different, and both decrypt back to the original plaintext

### Requirement: Integrity protection on decryption

Because GCM is authenticated, decryption of a tampered ciphertext SHALL fail rather than return corrupted plaintext.

#### Scenario: Tampered ciphertext is rejected

- **WHEN** a stored ciphertext is altered and then decryption is attempted
- **THEN** decryption raises an error and no plaintext is returned

### Requirement: PII is never exposed in logs or responses

The encryption utility SHALL NOT log plaintext or ciphertext, and decrypted PII SHALL only be produced where a use case explicitly requires it. Response schemas SHALL NOT include PII in clear text unless explicitly authorized.

#### Scenario: Encryption helper produces no plaintext log output

- **WHEN** the encrypt or decrypt helper is invoked
- **THEN** no plaintext or ciphertext value is written to application logs

### Requirement: Declarative encrypted column type

The system SHALL provide a SQLAlchemy column type that encrypts on write and decrypts on read, so future domain models can declare `[cifrado]` attributes declaratively. The type SHALL use the same AES-256 GCM utility.

#### Scenario: Encrypted column round-trip through ORM

- **WHEN** a model attribute declared with the encrypted column type is written and later read back through the ORM
- **THEN** the value stored in the database is ciphertext and the value read back through the model equals the original plaintext
