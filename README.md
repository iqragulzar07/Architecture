# Afrah Studio AI

### AI-Powered Architecture and Interior Design Assistant

Afrah Studio AI is an intelligent web application designed
to assist architects, interior designers and homeowners
with creative design, visualization and space planning.

## Features

### AI Image Generation
- Text-to-image generation
- Pollinations AI integration
- Custom interior design styles
- Colour customization
- Lighting customization
- Camera angle selection
- Multiple aspect ratios
- Image regeneration
- Image clipboard copying
- Generated image gallery

### AI Design Assistant
- Interactive AI chatbot
- Interior design recommendations
- Furniture suggestions
- Material selection
- Colour combinations
- Lighting recommendations
- Conversation history

### Machine Learning
- Dataset preprocessing
- Image feature extraction
- Duplicate image detection
- Data augmentation
- Support Vector Machine (SVM)
- Extra Trees Classifier
- Training and testing
- Room classification
- Accuracy evaluation
- Precision, recall and F1-score
- Confusion matrix
- Automatic model saving

### Budget Calculator
- Room area calculation
- Estimated cost per square metre
- Contingency calculation
- Total project cost
- Remaining budget calculation
- AED currency support

### Furniture Layout
- Bedroom
- Living room
- Kitchen
- Bathroom
- Dining room
- Office
- Illustrative 2D furniture placement

## Technologies Used

| Technology | Purpose |
|------------|---------|
| Python 3.12 | Backend development |
| Flask | Web application |
| HTML | Website structure |
| CSS | Website styling |
| JavaScript | Website functionality |
| Pollinations AI | AI image generation and chat |
| Scikit-learn | Machine learning |
| NumPy | Numerical processing |
| Pillow | Image processing |
| Joblib | Model storage |
| Requests | API communication |

## Installation

### Step 1 - Install Python

Install Python 3.12.

### Step 2 - Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 3 - Start the Application

```bash
python app.py --images
```

### Step 4 - Configure API Key

Create a Pollinations AI API key at:

https://enter.pollinations.ai/keys

Enter your API key when prompted in the terminal.

API availability depends on your account balance
and provider limits.

### Step 5 - Open the Website

Open the following address in your browser:

http://127.0.0.1:5090

## Model Training and Testing

Place your training dataset inside the project folder
using one of the supported locations.

- House_Room_Dataset/
- data/
- dataset/
- archive.zip

Run training and testing:

```bash
python app.py --train --images
```

Run training only:

```bash
python app.py --train-only
```

## Machine Learning Models

The application uses two machine learning algorithms.

1. Support Vector Machine (SVM)
2. Extra Trees Classifier

The dataset is divided into approximately:

- 80% training data
- 20% testing data

The trained models recognize room categories.

Pollinations AI performs image generation independently
of the room classification models.

## Project Structure

- app.py
- requirements.txt
- README.md
- .gitignore

## Security

API keys must remain private.

Sensitive credentials, training datasets, uploaded
photographs and generated images are excluded from
the repository.

## Future Improvements

- Advanced 3D room visualization
- AI-powered room redesign
- Real-time camera integration
- Furniture recommendations
- Automated floor plan generation
- Mobile application support

## Project Name

Afrah Studio AI

Architecture and Interior Design Intelligence

## Vercel deployment

Deploy from the folder containing app.py and requirements.txt.

Use the default Flask settings.

Check /api/config after deployment.

Set POLLINATIONS_API_KEY in Vercel for authenticated requests.

Restrict access before enabling a shared API key.

The hosted gallery uses browser storage.

Training and machine learning remain available locally.
