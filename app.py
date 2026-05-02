import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from world_data import get_all_countries, get_states, get_currency, WORLD_DATA
from itinerary_generator import ItineraryGenerator

app = Flask(__name__, static_folder='../frontend')
CORS(app)

itinerary_gen = ItineraryGenerator()

# Generic activity pools by interest
INTEREST_ACTIVITIES = {
    "Nature": ["Nature walk and wildlife spotting", "Visit national parks and reserves", "Scenic viewpoints and photography", "Botanical garden tour"],
    "History": ["Visit ancient monuments and ruins", "Guided museum tour", "Historic old town walk", "Heritage site exploration"],
    "Adventure": ["Trekking and hiking", "Water sports and rafting", "Zip-lining and climbing", "Jeep safari"],
    "Shopping": ["Local market and bazaar visit", "Shopping mall tour", "Souvenir hunting", "Street market exploration"],
    "Food": ["Local street food tour", "Cooking class experience", "Fine dining at local restaurant", "Food market visit"],
}

def get_activities_for_interest(interests_str):
    activities = []
    for interest in interests_str.split(','):
        key = interest.strip().capitalize()
        if key in INTEREST_ACTIVITIES:
            activities.extend(INTEREST_ACTIVITIES[key])
    if not activities:
        activities = INTEREST_ACTIVITIES["Nature"]
    return activities

@app.route('/api/countries', methods=['GET'])
def countries():
    return jsonify(get_all_countries())

@app.route('/api/states', methods=['GET'])
def states():
    country = request.args.get('country', '')
    return jsonify(get_states(country))

@app.route('/api/plan', methods=['POST'])
def plan_trip():
    data = request.json
    dest_country = data.get('destination', 'UK')
    selected_states_input = data.get('selectedStates', '')
    travel_type = data.get('travelType', 'Solo')
    budget_inr = float(data.get('budget', 100000))
    days = int(data.get('days', 5))
    interests = data.get('interests', 'Nature')

    if dest_country.lower() == 'india':
        return jsonify({"error": "India is the source. Please select another destination."}), 400

    # Validate country
    all_countries = get_all_countries()
    if dest_country not in all_countries:
        return jsonify({"error": f"Country '{dest_country}' not found."}), 404

    # States to use
    available_states = get_states(dest_country)
    selected_list = [s.strip() for s in selected_states_input.split(',') if s.strip()]
    if not selected_list:
        selected_list = available_states[:2]

    # Budget Classification
    category = "Moderate"
    if budget_inr < 70000:
        category = "Budget"
    elif budget_inr > 250000:
        category = "Luxury"

    # Currency Conversion
    currency_code, rate = get_currency(dest_country)
    converted_val = budget_inr * rate
    est_foreign = converted_val * 0.85
    est_inr = est_foreign / rate if rate > 0 else budget_inr

    # Build recommended places from selected states
    activities = get_activities_for_interest(interests)
    recommended_places = []
    
    # Helper for images (LoremFlickr is reliable for keyword-based travel images)
    def get_image_url(place_name):
        import random
        seed = random.randint(1, 2000)
        return f"https://loremflickr.com/600/400/{place_name.replace(' ', ',')},landmark/all?random={seed}"

    for i, state in enumerate(selected_list[:5]):
        recommended_places.append({
            "name": state,
            "type": interests,
            "activity": activities[i % len(activities)],
            "image_url": get_image_url(state)
        })
    # Fill to at least 5 places using other cities
    extra_states = [s for s in available_states if s not in selected_list]
    idx = 0
    while len(recommended_places) < 5 and idx < len(extra_states):
        place_name = extra_states[idx]
        recommended_places.append({
            "name": place_name,
            "type": interests,
            "activity": activities[(len(recommended_places)) % len(activities)],
            "image_url": get_image_url(place_name)
        })
        idx += 1

    # Exact Day Itinerary (Detailed with Pictures)
    itinerary = []
    
    # Helper for specific activity images
    def get_activity_image(place, activity_type, day_num):
        import random
        # Using a combination of city name and activity to get more specific images
        # Adding /all to avoid the default cat-only pool in LoremFlickr
        seed = random.randint(1, 2000)
        clean_place = place.replace(' ', ',')
        return f"https://loremflickr.com/600/400/{clean_place},{activity_type}/all?random={seed}"

    for i in range(1, days + 1):
        city = selected_list[(i - 1) % len(selected_list)]
        act = activities[(i - 1) % len(activities)]
        
        itinerary.append({
            "day": f"Day {i}",
            "city": city,
            "morning": {
                "title": f"Explore {city}",
                "desc": f"Start your morning by visiting top landmarks in {city}. Enjoy the fresh breeze and local culture.",
                "img": get_activity_image(city, "landmark", i)
            },
            "lunch": {
                "title": "Local Lunch Break",
                "desc": f"Enjoy authentic local cuisine at a highly-rated restaurant in {city}. Try the chef's special!",
                "img": get_activity_image(city, "food", i)
            },
            "afternoon": {
                "title": f"Main Activity: {act}",
                "desc": f"Dedicate your afternoon to {act.lower()}. This is the highlight of your day in {city}.",
                "img": get_activity_image(city, "activity", i)
            },
            "evening": {
                "title": "Street Shopping & Walk",
                "desc": f"Wander through the vibrant local markets of {city}. Perfect for street shopping and souvenir hunting.",
                "img": get_activity_image(city, "market", i)
            },
            "dinner": {
                "title": "Gourmet Dinner",
                "desc": f"End your day with a relaxing dinner. Experience the nightlife and evening charm of {city}.",
                "img": get_activity_image(city, "dinner", i)
            }
        })

    # Personalization Note
    type_tips = {
        "Solo": "Ideal for solo backpackers. Use public transport and stay in hostels to save money.",
        "Couple": "Perfect for a romantic getaway. Book private stays and enjoy candlelight dinners.",
        "Friends": "Great for group adventures. Book group tours for discounts on activities.",
        "Family": "Family-friendly. Focus on safe neighborhoods and kid-friendly attractions."
    }
    notes = f"{type_tips.get(travel_type, '')} Budget category: {category}. Focus areas: {', '.join(selected_list)}."

    result = {
        "destination_country": dest_country,
        "selected_states": selected_list,
        "recommended_places": recommended_places,
        "budget": {
            "input_inr": f"₹{budget_inr:,.0f}",
            "converted_currency": currency_code,
            "converted_value": f"{converted_val:,.2f}",
            "estimated_total_cost_foreign": f"{est_foreign:,.2f}",
            "estimated_total_cost_inr": f"₹{est_inr:,.0f}",
            "category": category
        },
        "itinerary": itinerary,
        "notes": notes
    }
    return jsonify(result)

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def static_proxy(path):
    return send_from_directory(app.static_folder, path)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
