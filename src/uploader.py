import os
import pickle
import time
import click
import requests
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build_from_document
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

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
            if os.path.isfile(os.path.join(directory, f)) 
            and f.lower().endswith(tuple(media_extensions))
            and not f.startswith('_temp_')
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
            self._create_media_items_with_retry(batch, uploaded_dir, failed_dir)

    def upload_single_file(self, file_path):
        directory = os.path.dirname(file_path)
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
        if not file_path.lower().endswith(tuple(media_extensions)) or os.path.basename(file_path).startswith('_temp_'):
            return

        token = self._get_upload_token(file_path)
        if token:
            batch = [{'path': file_path, 'token': token}]
            self._create_media_items_with_retry(batch, uploaded_dir, failed_dir)
        else:
            os.rename(file_path, os.path.join(failed_dir, os.path.basename(file_path)))

    def _create_media_items_with_retry(self, batch, uploaded_dir, failed_dir):
        retries = 3
        delay = 5
        
        for i in range(retries + 1):
            if not batch:
                break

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

                items_to_retry = []
                results = create_response.get('newMediaItemResults', [])
                for j, result in enumerate(results):
                    status = result.get('status', {})
                    message = status.get('message', 'Unknown error')
                    original_item = batch[j]
                    file_name = os.path.basename(original_item['path'])

                    if message.lower() in ('ok', 'success'):
                        click.echo(f"Successfully uploaded {file_name}")
                        os.rename(original_item['path'], os.path.join(uploaded_dir, file_name))
                    elif 'is already in the library' in message:
                        click.echo(f"Skipped {file_name} (already in library)")
                        os.rename(original_item['path'], os.path.join(uploaded_dir, file_name))
                    else:
                        click.echo(f"Failed to create media item for {file_name}: {message}. Will retry.")
                        items_to_retry.append(original_item)
                
                if not items_to_retry:
                    batch = []
                    break 

                batch = items_to_retry

            except HttpError as e:
                if e.resp.status in [429, 500, 502, 503, 504]:
                    click.echo(f"A server error occurred during batch creation: {e}. Retrying entire batch...")
                else:
                    click.echo(f"A non-retryable HTTP error occurred during batch creation: {e}")
                    for item in batch:
                        os.rename(item['path'], os.path.join(failed_dir, os.path.basename(item['path'])))
                    batch = []
                    break
            except Exception as e:
                click.echo(f"An unexpected error occurred during batch creation: {e}")

            if i < retries and batch:
                click.echo(f"Retrying {len(batch)} items in {delay} seconds...")
                time.sleep(delay)
                delay *= 2
                
                # Regenerate tokens for the next retry attempt
                new_batch = []
                for item in batch:
                    click.echo(f"Re-reading file to get new token for {os.path.basename(item['path'])}")
                    token = self._get_upload_token(item['path'])
                    if token:
                        new_batch.append({'path': item['path'], 'token': token})
                    else:
                        os.rename(item['path'], os.path.join(failed_dir, os.path.basename(item['path'])))
                batch = new_batch

        # Move any remaining items in the batch to failed
        if batch:
            click.echo(f"Giving up on {len(batch)} items after {retries} retries.")
            for item in batch:
                os.rename(item['path'], os.path.join(failed_dir, os.path.basename(item['path'])))

    def _get_upload_token(self, image_path):
        if self.creds and self.creds.expired and self.creds.refresh_token:
            self.creds.refresh(Request())
            with open('token.pickle', 'wb') as token:
                pickle.dump(self.creds, token)

        retries = 3
        delay = 1
        for i in range(retries + 1):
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
            except FileNotFoundError:
                # File was moved or deleted, probably by another process.
                return None
            except requests.exceptions.RequestException as e:
                if i < retries:
                    click.echo(f"Failed to get upload token for {os.path.basename(image_path)}: {e}. Retrying in {delay} seconds...")
                    time.sleep(delay)
                    delay *= 2
                else:
                    click.echo(f"Giving up on {os.path.basename(image_path)} after {retries} retries.")
                    return None
        return None