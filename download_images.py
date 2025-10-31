import firebase_admin
from firebase_admin import credentials, firestore
import requests
import os
from pathlib import Path
import re

# Initialize Firebase Admin SDK
def initialize_firebase(service_account_path):
    """
    Initialize Firebase with service account credentials
    Args:
        service_account_path: Path to your Firebase service account JSON file
    """
    cred = credentials.Certificate(service_account_path)
    firebase_admin.initialize_app(cred)
    return firestore.client()

def sanitize_filename(filename):
    """
    Remove or replace invalid characters from filename
    """
    # Remove invalid characters for filenames
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Remove leading/trailing spaces and dots
    filename = filename.strip('. ')
    return filename

def download_image(image_url, save_path):
    """
    Download image from URL and save to specified path
    Args:
        image_url: URL of the image to download
        save_path: Path where the image will be saved
    Returns:
        Boolean indicating success or failure
    """
    try:
        response = requests.get(image_url, stream=True, timeout=30)
        response.raise_for_status()
        
        with open(save_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        print(f"✓ Downloaded image: {save_path}")
        return True
    except Exception as e:
        print(f"✗ Failed to download image from {image_url}: {str(e)}")
        return False

def create_person_text_file(person_data, image_paths, save_dir):
    """
    Create a text file with person's information
    Args:
        person_data: Dictionary containing person's data
        image_paths: List of paths to the downloaded images
        save_dir: Directory where the text file will be saved
    """
    person_name = person_data.get('name', 'Unknown')
    safe_name = sanitize_filename(person_name)
    text_file_path = os.path.join(save_dir, f"{safe_name}_info.txt")
    
    try:
        with open(text_file_path, 'w', encoding='utf-8') as f:
            f.write(f"Person Name: {person_name}\n")
            f.write(f"Relation: {person_data.get('relation', 'N/A')}\n")
            f.write(f"Info: {person_data.get('info', 'N/A')}\n")
            f.write(f"\nImages:\n")
            for i, img_path in enumerate(image_paths, 1):
                f.write(f"  {i}. {os.path.basename(img_path)}\n")
        
        print(f"✓ Created text file: {text_file_path}")
        return text_file_path
    except Exception as e:
        print(f"✗ Failed to create text file for {person_name}: {str(e)}")
        return None

def get_image_extension(url):
    """
    Extract file extension from URL or default to .jpg
    """
    # Try to get extension from URL
    path = url.split('?')[0]  # Remove query parameters
    ext = os.path.splitext(path)[1].lower()
    
    # If no valid extension found, default to .jpg
    if ext not in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']:
        ext = '.jpg'
    
    return ext

def process_persons_collection(db, output_dir='persons_data'):
    """
    Process all documents in the persons collection
    Args:
        db: Firestore database client
        output_dir: Directory where person subfolders will be created
    """
    # Create main output directory
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*60}")
    print(f"Starting to process persons collection...")
    print(f"{'='*60}\n")
    
    # Get all documents from persons collection
    persons_ref = db.collection('persons')
    docs = persons_ref.stream()
    
    processed_count = 0
    success_count = 0
    
    for doc in docs:
        person_data = doc.to_dict()
        person_name = person_data.get('name', f'person_{doc.id}')
        
        print(f"\nProcessing: {person_name}")
        print(f"-" * 40)
        
        # Create safe folder name for this person
        safe_name = sanitize_filename(person_name)
        person_folder = os.path.join(output_dir, safe_name)
        Path(person_folder).mkdir(parents=True, exist_ok=True)
        
        # List to store successfully downloaded image paths
        downloaded_images = []
        
        # Process all photo fields (photo, photo2, photo3)
        photo_fields = ['photo', 'photo2', 'photo3']
        
        for photo_field in photo_fields:
            photo_url = person_data.get(photo_field, '')
            
            if not photo_url:
                print(f"  ⊘ No {photo_field} URL found")
                continue
            
            # Create filename for this image
            image_extension = get_image_extension(photo_url)
            
            # Name images as: PersonName_1.jpg, PersonName_2.jpg, etc.
            photo_number = photo_field.replace('photo', '')
            if photo_number == '':
                photo_number = '1'
            
            image_filename = f"{safe_name}_{photo_number}{image_extension}"
            image_path = os.path.join(person_folder, image_filename)
            
            # Download image
            if download_image(photo_url, image_path):
                downloaded_images.append(image_path)
        
        # Create text file with person's information if at least one image was downloaded
        if downloaded_images:
            create_person_text_file(person_data, downloaded_images, person_folder)
            success_count += 1
        else:
            print(f"✗ No images downloaded for {person_name}")
        
        processed_count += 1
    
    print(f"\n{'='*60}")
    print(f"Processing complete!")
    print(f"Total persons processed: {processed_count}")
    print(f"Persons with downloaded images: {success_count}")
    print(f"{'='*60}\n")
    print(f"Data saved to: {os.path.abspath(output_dir)}")
    print(f"\nFolder structure:")
    print(f"{output_dir}/")
    print(f"  ├── PersonName1/")
    print(f"  │   ├── PersonName1_1.jpg")
    print(f"  │   ├── PersonName1_2.jpg")
    print(f"  │   ├── PersonName1_3.jpg")
    print(f"  │   └── PersonName1_info.txt")
    print(f"  ├── PersonName2/")
    print(f"  │   └── ...")
    print(f"  └── ...")

def get_reminders_data(db):
    """
    Optional: Retrieve all reminders data
    Args:
        db: Firestore database client
    Returns:
        List of reminder documents
    """
    print(f"\n{'='*60}")
    print(f"Retrieving reminders collection...")
    print(f"{'='*60}\n")
    
    reminders_ref = db.collection('reminders')
    docs = reminders_ref.stream()
    
    reminders = []
    for doc in docs:
        reminder_data = doc.to_dict()
        reminder_data['id'] = doc.id
        reminders.append(reminder_data)
        print(f"Reminder: {reminder_data.get('title', 'Untitled')}")
    
    print(f"\nTotal reminders: {len(reminders)}\n")
    return reminders

def main():
    """
    Main function to run the script
    """
    # Path to your Firebase service account JSON file
    # Download this from Firebase Console -> Project Settings -> Service Accounts
    SERVICE_ACCOUNT_PATH = 'cred.json'
    
    # Output directory for downloaded files
    OUTPUT_DIR = 'persons_data'
    
    try:
        # Initialize Firebase
        print("Initializing Firebase connection...")
        db = initialize_firebase(SERVICE_ACCOUNT_PATH)
        print("✓ Firebase initialized successfully\n")
        
        # Process persons collection
        process_persons_collection(db, OUTPUT_DIR)
        
        # Optional: Get reminders data
        # Uncomment the line below if you want to retrieve reminders as well
        # reminders = get_reminders_data(db)
        
    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        print("\nMake sure you have:")
        print("1. Installed required packages: pip install firebase-admin requests")
        print("2. Downloaded your Firebase service account key")
        print("3. Updated SERVICE_ACCOUNT_PATH in the script")

if __name__ == "__main__":
    main()