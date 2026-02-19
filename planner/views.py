
from django.shortcuts import render
from django.http import JsonResponse
import requests
import os
from datetime import datetime
from .models import Trip
def home(request):
    return render(request, 'home/index.html')

def search(request):
    destination = request.GET.get('destination', '').strip()
    travel_date = request.GET.get('date', '')

    if not destination:
        return render(request, 'search_result.html', {
            'error': 'Please enter a destination',
            'destination': '—',
            'date': travel_date,
        })

    context = {
        'destination': destination,
        'date': travel_date or 'Not selected',
        'weather': 'Loading...',
        'temperature': '—',
        'hotels': [],
        'flights': [],
        'google_maps_url': f"https://www.google.com/maps/search/?api=1&query={destination.replace(' ', '+')}",
    }

    
    # 1. Current Weather (OpenWeatherMap)
    
    weather_key = os.getenv('OPENWEATHER_API_KEY')
    if weather_key:
        try:
            url = f"http://api.openweathermap.org/data/2.5/weather?q={destination}&appid={weather_key}&units=metric"
            resp = requests.get(url, timeout=6).json()
            if resp.get('cod') == 200:
                context['weather'] = resp['weather'][0]['description'].capitalize()
                context['temperature'] = f"{resp['main']['temp']} °C"
            else:
                context['weather'] = 'Could not fetch weather'
        except Exception:
            context['weather'] = 'Weather service unavailable'
    else:
        context['weather'] = '(OpenWeather API key missing)'

    
    # 2. Suggested Hotels (Google Places Nearby Search)
    
    google_key = os.getenv('GOOGLE_API_KEY')
    if google_key:
        try:
            url = (
                f"https://maps.googleapis.com/maps/api/place/nearbysearch/json?"
                f"keyword=hotel+{destination}&"
                f"type=lodging&"
                f"rankby=prominence&"
                f"key={google_key}"
            )
            resp = requests.get(url, timeout=8).json()
            if resp.get('status') == 'OK':
                context['hotels'] = [
                    place['name'] + (f" ({place.get('rating', '—')} ★)" if 'rating' in place else "")
                    for place in resp.get('results', [])[:5]
                ]
            else:
                context['hotels'] = ['No hotels found or invalid request']
        except Exception:
            context['hotels'] = ['Hotel search unavailable']
    else:
        context['hotels'] = ['(Google API key missing)']

    
    # 3. Suggested Flights (Amadeus – test environment)
    
    amadeus_key = os.getenv(' AMADEUS_API_KEY ')
    amadeus_secret = os.getenv(' AMADEUS_API_SECRET ')

    if amadeus_key and amadeus_secret and travel_date:
        try:
            
            # Get access token

            token_resp = requests.post(
                "https://test.api.amadeus.com/v1/security/oauth2/token",
                data={
                    'grant_type': 'client_credentials',
                    'client_id': amadeus_key,
                    'client_secret': amadeus_secret
                },
                timeout=10
            ).json()

            token = token_resp.get('access_token')
            if token:
                
                
                dest_iata = destination[:3].upper()  # simplistic – better to use Amadeus Airport Search later
                flights_url = (
                    f"https://test.api.amadeus.com/v2/shopping/flight-offers?"
                    f"originLocationCode=NBO&"
                    f"destinationLocationCode={dest_iata}&"
                    f"departureDate={travel_date}&"
                    f"adults=1&"
                    f"max=4"
                )
                headers = {'Authorization': f'Bearer {token}'}
                flights_resp = requests.get(flights_url, headers=headers, timeout=12).json()

                if 'data' in flights_resp and flights_resp['data']:
                    context['flights'] = [
                        f"{o['itineraries'][0]['segments'][0]['carrierCode']} – "
                        f"{o['price']['total']} {o['price']['currency']}"
                        for o in flights_resp['data']
                    ]
                else:
                    context['flights'] = ['No flights found in test data']
            else:
                context['flights'] = ['Amadeus login failed']
        except Exception as e:
            context['flights'] = ['Flight search error']
    else:
        context['flights'] = ['(Amadeus keys or date missing)']

    return render(request, 'search_result.html', context)





def plan_trip(request):
    if request.method == 'POST':
        destination = request.POST.get('destination')
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        budget = float(request.POST.get('budget'))

        # Fetch weather (teaching: API call with requests)
        weather_api_key = os.getenv('OPENWEATHER_API_KEY')
        weather_url = f"http://api.openweathermap.org/data/2.5/weather?q={destination}&appid={weather_api_key}&units=metric"
        weather_response = requests.get(weather_url).json()
        weather = weather_response.get('weather', [{}])[0].get('description', 'Unknown') if 'weather' in weather_response else 'Error'

        # Fetch places/hotels (Google Places - nearby search)
        google_api_key = os.getenv('GOOGLE_API_KEY')
        places_url = f"https://maps.googleapis.com/maps/api/place/nearbysearch/json?location=0,0&radius=5000&type=point_of_interest&keyword={destination}&key={google_api_key}"
        places_response = requests.get(places_url).json()
        places = [place['name'] for place in places_response.get('results', [])[:3]]  # Top 3 suggestions

        hotels_url = f"https://maps.googleapis.com/maps/api/place/nearbysearch/json?location=0,0&radius=5000&type=lodging&keyword={destination}&key={google_api_key}"
        hotels_response = requests.get(hotels_url).json()
        hotels = [hotel['name'] for hotel in hotels_response.get('results', [])[:3]]

        # Amadeus for flights (simplified - get flight offers)
        amadeus_key = os.getenv('AMADEUS_API_KEY')
        amadeus_secret = os.getenv('AMADEUS_API_SECRET')
        token_url = "https://test.api.amadeus.com/v1/security/oauth2/token"
        token_data = {
            'grant_type': 'client_credentials',
            'client_id': amadeus_key,
            'client_secret': amadeus_secret
        }
        token_response = requests.post(token_url, data=token_data).json()
        access_token = token_response.get('access_token')

        flights_url = f"https://test.api.amadeus.com/v2/shopping/flight-offers?originLocationCode=NBO&destinationLocationCode={destination[:3].upper()}&departureDate={start_date}&returnDate={end_date}&adults=1&max=3"
        headers = {'Authorization': f'Bearer {access_token}'}
        flights_response = requests.get(flights_url, headers=headers).json()
        flights = [f"Flight price: {offer['price']['total']} {offer['price']['currency']}" for offer in flights_response.get('data', [])]

        # Simple budget itinerary (teaching: logic with conditions)
        days = (datetime.strptime(end_date, '%Y-%m-%d') - datetime.strptime(start_date, '%Y-%m-%d')).days
        daily_budget = budget / days if days > 0 else budget
        itinerary = f"Day 1: Arrive, check into {hotels[0] if hotels else 'hotel'}. Visit {places[0] if places else 'place'}.\n"
        if daily_budget < 100:
            itinerary += "Budget tip: Focus on free attractions.\n"
        else:
            itinerary += "Splurge on a tour.\n"
        # Add more days logically...

        # Save to model (optional)
        trip = Trip(destination=destination, start_date=start_date, end_date=end_date, budget=budget, itinerary=itinerary)
        trip.save()

        context = {
            'destination': destination,
            'weather': weather,
            'places': places,
            'hotels': hotels,
            'flights': flights,
            'itinerary': itinerary
        }
        return render(request, 'planner/result.html', context)
    return JsonResponse({'error': 'Invalid request'})

# Create your views here.
