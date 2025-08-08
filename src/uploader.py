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
        os.makedirs(uploaded_dir, exist_ok=True)

        image_extensions = {'.png', '.jpg', '.jpeg', '.gif', '.bmp'}
        image_files = [
            f for f in os.listdir(directory) 
            if os.path.isfile(os.path.join(directory, f)) and f.lower().endswith(tuple(image_extensions))
        ]
        if not image_files:
            click.echo("No image files found in the specified directory.")
            return

        for image_file in image_files:
            full_path = os.path.join(directory, image_file)
            self._upload_single_photo(full_path, self.creds, uploaded_dir)

    def _upload_single_photo(self, image_path, creds, uploaded_dir):
        try:
            # Step 1: Get the upload URL
            upload_url = "https://photoslibrary.googleapis.com/v1/uploads"
            
            # Step 2: Upload the image and get an upload token
            with open(image_path, 'rb') as image_file:
                headers = {
                    'Authorization': 'Bearer ' + creds.token,
                    'Content-Type': 'application/octet-stream',
                    'X-Goog-Upload-File-Name': os.path.basename(image_path),
                    'X-Goog-Upload-Protocol': 'raw',
                }
                response = requests.post(upload_url, data=image_file, headers=headers)
                response.raise_for_status()
                upload_token = response.content.decode('utf-8')

            if not upload_token:
                click.echo(f"Failed to get upload token for {os.path.basename(image_path)}")
                return

            # Step 3: Create the media item
            create_response = self.service.mediaItems().batchCreate(
                body={
                    "newMediaItems": [
                        {
                            "description": os.path.basename(image_path),
                            "simpleMediaItem": {
                                "uploadToken": upload_token
                            }
                        }
                    ]
                }
            ).execute()

            result = create_response.get('newMediaItemResults', [])[0]
            status = result.get('status', {})
            message = status.get('message', 'Unknown error')

            if message.lower() in ('ok', 'success'):
                click.echo(f"Successfully uploaded {os.path.basename(image_path)}")
                os.rename(image_path, os.path.join(uploaded_dir, os.path.basename(image_path)))
            # Handle cases where the image was already uploaded, which Google reports as an error
            elif 'is already in the library' in message:
                 click.echo(f"Skipped {os.path.basename(image_path)} (already in library)")
                 os.rename(image_path, os.path.join(uploaded_dir, os.path.basename(image_path)))
            else:
                click.echo(f"Failed to create media item for {os.path.basename(image_path)}: {message}")

        except Exception as e:
            click.echo(f"An error occurred during the upload of {os.path.basename(image_path)}: {e}")