# Spotify Stream Forecast

A FastAPI and HTML application that predicts a song's expected stream count using a blend of Gradient Boosting and Random Forest machine-learning models.

**Deployed application:** [https://spotify-main-1.onrender.com](https://spotify-main-1.onrender.com)

## Features

- Interactive song prediction interface
- Album and album-type selection
- Health and album-list API endpoints
- Single-song and batch predictions
- Input validation and clear API errors

## Project Structure

```text
index.html       # Web interface
style.css        # Interface styles
script.js        # Frontend behavior
main.py          # FastAPI application
predictor.py     # Model loading and prediction logic
requirements.txt # Python dependencies
models/          # Serialized machine-learning models
```

## Requirements

- Python 3.10 or newer
- A virtual environment is recommended

## Setup

From the project directory:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

On Windows, activate the environment with:

```bash
venv\Scripts\activate
```

## Run the Application

```bash
uvicorn main:app --reload
```

Open [http://localhost:8000](http://localhost:8000) in a browser.

Interactive API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

## API

### Health check

```http
GET /health
```

### Known albums

```http
GET /albums
```

### Predict streams

```http
POST /predict
Content-Type: application/json
```

Example request:

```json
{
  "album_name": "ODDINARY",
  "album_type": "Mini Album",
  "release_year": 2022,
  "bpm": 128,
  "avg_percent_song_played": 72.5,
  "song_length_sec": 185
}
```

Example response:

```json
{
  "predicted_streams": 63.28,
  "gb_prediction": 58.90,
  "rf_prediction": 67.66,
  "album_known": true
}
```

Predictions are returned in millions of streams.
