# Data Directory

This directory is used for shared data across services.

## Structure

```
data/
├── uploads/          # Uploaded shelf images
├── models/           # ML model weights and configs
├── planograms/       # Planogram configurations
├── reports/          # Generated reports and exports
└── backups/          # Database backups
```

## Usage

This directory is mounted as a volume in Docker containers and accessible to all services for storing and retrieving data.

## Note

This directory is excluded from git via `.gitignore`. Do not commit sensitive data or large model files.
