import os
import pickle
import click
import requests
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build_from_document
from googleapiclient.http import MediaFileUpload

class Uploader:
    def __init__(self, api_service_name, api_version, scopes):
        self.api_service_name = api_service_name
        self.api_version = api_version
        self.scopes = scopes
        self.creds = self._get_credentials()
        self.service = self._get_service()

    def _get_service(self):
        with open('photoslibrary_v1.json', 'r') as f:
            doc = f.read()
        return build_from_document(doc, credentials=self.creds)

    def _get_credentials(self):
        creds = None
        token_path = 'token.pickle'
        client_secrets_path = 'client_secret.json'

        if os.path.exists(token_path):
            with open(token_path, 'rb') as token:
                creds = pickle.load(token)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(client_secrets_path):
                    click.echo(f"Error: '{client_secrets_path}' not found. Please download your credentials from the Google Cloud Console and place it in the root directory.")
                    raise click.Abort()
                flow = InstalledAppFlow.from_client_secrets_file(client_secrets_path, self.scopes)
                creds = flow.run_local_server(port=0)
            with open(token_path, 'wb') as token:
                pickle.dump(creds, token)
        return creds

    def upload_photos(self, directory):
        uploaded_dir = os.path.join(directory, 'uploaded')
        failed_dir = os.path.join(directory, 'failed')
        os.makedirs(uploaded_dir, exist_ok=True)
        os.makedirs(failed_dir, exist_ok=True)

        media_extensions = {
            # Photos
            '.png', '.jpg', '.jpeg', '.gif', '.bmp',
            # Videos
            '.mp4', '.mov', '.mkv', '.avi', '.wmv', '.m4v', '.mpg'
        }
        media_files = [
            f for f in os.listdir(directory)
            if os.path.isfile(os.path.join(directory, f)) and f.lower().endswith(tuple(media_extensions))
        ]
        if not media_files:
            click.echo("No media files found in the specified directory.")
            return

        upload_tokens = []
        for media_file in media_files:
            full_path = os.path.join(directory, media_file)
            token = self._get_upload_token(full_path)
            if token:
                upload_tokens.append({'path': full_path, 'token': token})
            else:
                # Move files that failed to get a token
                os.rename(full_path, os.path.join(failed_dir, os.path.basename(full_path)))

        # Process in batches of 50
        for i in range(0, len(upload_tokens), 50):
            batch = upload_tokens[i:i + 50]
            new_media_items = [
                {
                    "description": os.path.basename(item['path']),
                    "simpleMediaItem": {
                        "uploadToken": item['token']
                    }
                } for item in batch
            ]

            try:
                create_response = self.service.mediaItems().batchCreate(
                    body={"newMediaItems": new_media_items}
                ).execute()

                for i, result in enumerate(create_response.get('newMediaItemResults', [])):
                    status = result.get('status', {})
                    message = status.get('message', 'Unknown error')
                    original_path = batch[i]['path']
                    file_name = os.path.basename(original_path)

                    if message.lower() in ('ok', 'success'):
                        click.echo(f"Successfully uploaded {file_name}")
                        os.rename(original_path, os.path.join(uploaded_dir, file_name))
                    elif 'is already in the library' in message:
                        click.echo(f"Skipped {file_name} (already in library)")
                        os.rename(original_path, os.path.join(uploaded_dir, file_name))
                    else:
                        click.echo(f"Failed to create media item for {file_name}: {message}")
                        os.rename(original_path, os.path.join(failed_dir, file_name))

            except Exception as e:
                click.echo(f"An error occurred during batch creation: {e}")
                # Move all files in the batch to failed
                for item in batch:
                    original_path = item['path']
                    file_name = os.path.basename(original_path)
                    os.rename(original_path, os.path.join(failed_dir, file_name))

    def _get_upload_token(self, image_path):
        try:
            upload_url = "https://photoslibrary.googleapis.com/v1/uploads"
            with open(image_path, 'rb') as image_file:
                headers = {
                    'Authorization': 'Bearer ' + self.creds.token,
                    'Content-Type': 'application/octet-stream',
                    'X-Goog-Upload-File-Name': os.path.basename(image_path),
                    'X-Goog-Upload-Protocol': 'raw',
                }
                response = requests.post(upload_url, data=image_file, headers=headers)
                response.raise_for_status()
                return response.content.decode('utf-8')
        except Exception as e:
            click.echo(f"Failed to get upload token for {os.path.basename(image_path)}: {e}")
            return None