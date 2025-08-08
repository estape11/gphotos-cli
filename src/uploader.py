import os
import pickle
import click
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build_from_document
from googleapiclient.http import MediaFileUpload

class Uploader:
    def __init__(self, api_service_name, api_version, scopes):
        self.api_service_name = api_service_name
        self.api_version = api_version
        self.scopes = scopes
        self.service = self._get_service()

    def _get_service(self):
        creds = self._get_credentials()
        with open('photoslibrary_v1.json', 'r') as f:
            doc = f.read()
        return build_from_document(doc, credentials=creds)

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
        image_files = [f for f in os.listdir(directory) if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp'))]
        if not image_files:
            click.echo("No image files found in the specified directory.")
            return

        for image_file in image_files:
            full_path = os.path.join(directory, image_file)
            self._upload_single_photo(full_path)

    def _upload_single_photo(self, image_path):
        try:
            upload_token_response = self.service.uploads().upload(
                body=MediaFileUpload(image_path, resumable=True)
            ).execute()

            upload_token = upload_token_response.get('uploadToken')

            if upload_token:
                create_item_response = self.service.mediaItems().batchCreate(
                    body={
                        "newMediaItems": [
                            {
                                "simpleMediaItem": {
                                    "uploadToken": upload_token
                                }
                            }
                        ]
                    }
                ).execute()
                
                status = create_item_response["newMediaItemResults"][0].get("status")
                if status.get("message") == "OK":
                    click.echo(f"Successfully uploaded {os.path.basename(image_path)}")
                else:
                    click.echo(f"Failed to upload {os.path.basename(image_path)}: {status.get('message')}")

        except Exception as e:
            click.echo(f"An error occurred: {e}")