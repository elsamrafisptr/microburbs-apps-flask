import requests
import json
import math 
from flask import Flask, request, jsonify, render_template
from typing import List, Dict, Any

app = Flask(__name__)

AUTH_TOKEN = "test"
HEADERS = {
    "Authorization": f"Bearer {AUTH_TOKEN}",
    "Content-Type": "application/json",
}


def fetch_market_data_internal(suburb: str, metric: str, property_type: str) -> List[Dict[str, Any]]:
    params = {
        "suburb": suburb,
        "metric": metric,
        "property_type": property_type,
    }

    try:
        response = requests.get("https://www.microburbs.com.au/report_generator/api/suburb/market", headers=HEADERS, params=params, timeout=10)
        response.raise_for_status()

        data = response.json()
        results_list = data.get('results', [])

        if not results_list or not isinstance(results_list[0], list):
            print(f"Malformed API response for {suburb}: 'results' field missing or incorrect structure.")
            return []

        time_series_data = results_list[0]
        extracted_data = []

        for item in time_series_data:
            date = item.get('date')
            suburb_value = item.get('value')
            
            cr_value = item.get('cr', {}).get('value')
            sa3_value = item.get('sa3', {}).get('value')

            extracted_data.append({
                "date": date,
                f"{item.get('area_name', 'Suburb')} Value": suburb_value,
                f"{item.get('sa3', {}).get('area_name', 'SA3')} Value": sa3_value,
                f"{item.get('cr', {}).get('area_name', 'CR')} Value": cr_value,
            })
            
        return extracted_data

    except requests.exceptions.RequestException as e:
        print(f"API Request Error: {e}")
        return []
    except json.JSONDecodeError:
        print("JSON Decode Error: API returned non-JSON data.")
        return []
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return []

def clean_property_attributes(listing: Dict[str, Any]) -> Dict[str, Any]:
    if 'attributes' in listing and isinstance(listing['attributes'], dict):
        attributes = listing['attributes']
        for key, value in attributes.items():
            
            if isinstance(value, str) and (value.lower() == 'none' or value.lower() == 'nan'):
                attributes[key] = None
                continue

            if isinstance(value, float):
                if math.isnan(value) or math.isinf(value):
                    attributes[key] = None
                    continue
            
            if key in ['bedrooms', 'bathrooms', 'garage_spaces']:
                if attributes[key] is not None and not isinstance(attributes[key], int):
                    try:
                        attributes[key] = int(attributes[key]) 
                    except (ValueError, TypeError):
                        attributes[key] = None
                        
    return listing


def fetch_property_listings_internal(suburb: str, property_type: str) -> List[Dict[str, Any]]:
    params = {
        "suburb": suburb,
        "property_type": property_type,
    }

    try:
        response = requests.get(
            "https://www.microburbs.com.au/report_generator/api/suburb/properties", 
            headers=HEADERS, 
            params=params, 
            timeout=10
        )
        response.raise_for_status()

        data = response.json()
        
        raw_results = data.get('results', [])
        cleaned_results = [clean_property_attributes(listing) for listing in raw_results]
        
        return cleaned_results

    except requests.exceptions.RequestException as e:
        print(f"API Request Error for properties: {e}")
        return []
    except json.JSONDecodeError:
        print("JSON Decode Error for properties: API returned non-JSON data.")
        return []
    except Exception as e:
        print(f"An unexpected error occurred during properties fetch: {e}")
        return []


@app.route('/api/market', methods=['GET'])
def market_data_endpoint():
    suburb = request.args.get('suburb')
    metric = request.args.get('metric')
    property_type = request.args.get('property_type')

    if not all([suburb, metric, property_type]):
        return jsonify({
            "error": "Missing required parameters.",
            "required": ["suburb", "metric", "property_type"]
        }), 400

    data = fetch_market_data_internal(suburb, metric, property_type)

    if data:
        return jsonify({
            "suburb": suburb,
            "metric": metric,
            "property_type": property_type,
            "time_series": data
        }), 200
    else:
        return jsonify({"error": f"Could not retrieve data for {suburb}. Check API configuration or suburb name."}), 500

@app.route('/api/properties', methods=['GET'])
def property_listings_endpoint():
    suburb = request.args.get('suburb')
    property_type = request.args.get('property_type')

    if not all([suburb, property_type]):
        return jsonify({
            "error": "Missing required parameters.",
            "required": ["suburb", "property_type"]
        }), 400

    results = fetch_property_listings_internal(suburb, property_type)

    if results:
        return jsonify({
            "suburb": suburb,
            "property_type": property_type,
            "results": results 
        }), 200
    else:
        return jsonify({
            "error": f"Could not retrieve property listings for {suburb}. Check API configuration or suburb name."
        }), 500


@app.route('/')
def home_page():
    return render_template('homepage/index.html')

@app.route('/sale')
def sale_page():
    return render_template('sale/index.html') 

@app.route('/market')
def market_page():
    return render_template('market/index.html')


if __name__ == '__main__':
    app.run(debug=True)
