#!/bin/bash

# Setup script for Resume Parser Backend

echo "Setting up Resume Parser Backend..."

# Install Python dependencies
echo "Installing Python dependencies..."
pip install -r app/requirements.txt

# Download NLTK data
echo "Downloading NLTK data..."
python -c "
import nltk
nltk.download('punkt')
nltk.download('stopwords')
nltk.download('averaged_perceptron_tagger')
nltk.download('wordnet')
print('NLTK data downloaded successfully')
"

echo "Setup completed successfully!"
echo "You can now run the server with: uvicorn main:app --reload"
