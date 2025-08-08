# Google Photos CLI Uploader

A command-line tool to upload photos to Google Photos.

## Features

- Upload photos from a specified directory.
- Authenticate with the Google Photos API using OAuth 2.0.

## Setup

1.  **Prerequisites:**
    - Python 3.9+
    - Pip

2.  **Installation:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Authentication:**
    - Follow the instructions to enable the Google Photos API and download your `client_secret.json`.
    - Place the `client_secret.json` file in the root of the project.

## Usage

```bash
python -m src.main upload --directory <path_to_your_photos>
```
