import os
import json
from datetime import datetime

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    abort,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# Optional heavy libs imported lazily in route function to speed startup


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "app.db")


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    with app.app_context():
        db.create_all()

    register_routes(app)
    return app


db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    preferences = db.Column(db.Text, nullable=True)  # JSON string
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    itineraries = db.relationship("Itinerary", backref="user", lazy=True)


class Itinerary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    places = db.Column(db.Text, nullable=False)  # JSON array of places with lat/lng
    route_geojson = db.Column(db.Text, nullable=True)  # GeoJSON LineString or MultiLineString
    segment_distances_km = db.Column(db.Text, nullable=True)  # JSON array of floats
    total_distance_km = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate the great circle distance between two points on Earth in kilometers."""
    from math import radians, sin, cos, asin, sqrt
    
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    c = 2 * asin(sqrt(a))
    return 6371.0088 * c


def astar_tsp_optimization(points):
    """
    A* algorithm for Traveling Salesman Problem optimization.
    Uses minimum spanning tree as heuristic for better path finding.
    """
    import heapq
    from math import inf
    
    n = len(points)
    if n <= 2:
        return list(range(n))
    
    # Pre-calculate all pairwise distances
    distances = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            dist = haversine_distance(points[i][0], points[i][1], points[j][0], points[j][1])
            distances[i][j] = distances[j][i] = dist
    
    def mst_heuristic(unvisited):
        """Calculate minimum spanning tree heuristic for remaining unvisited cities."""
        if len(unvisited) <= 1:
            return 0
        
        # Prim's algorithm for MST
        mst_cost = 0
        visited_mst = {unvisited[0]}
        remaining_mst = set(unvisited[1:])
        
        while remaining_mst:
            min_dist = inf
            next_city = None
            
            for v in visited_mst:
                for u in remaining_mst:
                    if distances[v][u] < min_dist:
                        min_dist = distances[v][u]
                        next_city = u
            
            if next_city is not None:
                mst_cost += min_dist
                visited_mst.add(next_city)
                remaining_mst.remove(next_city)
        
        return mst_cost
    
    # A* search
    # State: (current_city, visited_set, path, g_cost)
    start_state = (0, frozenset([0]), [0], 0)
    heap = [(0, start_state)]  # (f_cost, state)
    visited = set()
    
    while heap:
        f_cost, (current, visited_set, path, g_cost) = heapq.heappop(heap)
        
        # Check if we've visited all cities
        if len(visited_set) == n:
            # Return to start if needed
            total_cost = g_cost + distances[current][0]
            return path
        
        # Skip if we've seen this state before
        state_key = (current, visited_set)
        if state_key in visited:
            continue
        visited.add(state_key)
        
        # Explore all unvisited cities
        for next_city in range(n):
            if next_city not in visited_set:
                new_visited = visited_set | {next_city}
                new_path = path + [next_city]
                new_g_cost = g_cost + distances[current][next_city]
                
                # Calculate heuristic (MST of remaining cities)
                remaining = [i for i in range(n) if i not in new_visited]
                h_cost = mst_heuristic(remaining)
                
                # Add cost to return to start if this is the last city
                if len(new_visited) == n:
                    h_cost += distances[next_city][0]
                
                f_cost = new_g_cost + h_cost
                
                heapq.heappush(heap, (f_cost, (next_city, new_visited, new_path, new_g_cost)))
    
    # Fallback to nearest neighbor if A* fails
    return nearest_neighbor_fallback(points, distances)


def nearest_neighbor_fallback(points, distances):
    """Fallback to nearest neighbor algorithm."""
    n = len(points)
    path = [0]
    unvisited = set(range(1, n))
    current = 0
    
    while unvisited:
        next_city = min(unvisited, key=lambda x: distances[current][x])
        path.append(next_city)
        unvisited.remove(next_city)
        current = next_city
    
    return path


def nearest_neighbor_optimization(points):
    """Fast nearest neighbor algorithm for many points."""
    n = len(points)
    if n <= 2:
        return list(range(n))
    
    # Pre-calculate all pairwise distances
    distances = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            dist = haversine_distance(points[i][0], points[i][1], points[j][0], points[j][1])
            distances[i][j] = distances[j][i] = dist
    
    return nearest_neighbor_fallback(points, distances)


def optimize_waypoints_for_destination(waypoints, destination, start_point=None, use_fallback=False):
    """
    Optimize waypoints considering their position in a path with fixed start and destination.
    Prioritizes minimizing total segment distances rather than treating as pure TSP.
    """
    if not waypoints:
        return []
    
    n = len(waypoints)
    if n == 1:
        return [0]
    
    # Convert to distances matrix
    distances = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            dist = haversine_distance(waypoints[i][0], waypoints[i][1], waypoints[j][0], waypoints[j][1])
            distances[i][j] = distances[j][i] = dist
    
    if use_fallback or n <= 4:
        # Use greedy approach optimized for destination routing
        return greedy_destination_optimization(waypoints, distances, start_point, destination)
    else:
        # Use A* for smaller sets
        return astar_destination_optimization(waypoints, distances, start_point, destination)


def greedy_destination_optimization(waypoints, distances, start_point, destination):
    """Greedy algorithm that tries paths aiming toward the destination."""
    n = len(waypoints)
    unvisited = set(range(n))
    best_path = None
    best_total_distance = float('inf')
    
    # Try different starting points to find the best overall path
    for start_idx in range(n):
        path = [start_idx]
        unvisited_copy = unvisited - {start_idx}
        current = start_idx
        total_distance = 0
        
        # Add distance from start point to first waypoint
        if start_point:
            total_distance += haversine_distance(
                start_point[0], start_point[1],
                waypoints[current][0], waypoints[current][1]
            )
        
        while unvisited_copy:
            # Find next point that makes progress toward destination
            best_next = None
            best_score = float('inf')
            
            for next_idx in unvisited_copy:
                segment_distance = distances[current][next_idx]
                
                # Bonus for moving toward destination
                current_lat, current_lng = waypoints[current]
                next_lat, next_lng = waypoints[next_idx]
                dest_lat, dest_lng = destination
                
                # Calculate how much closer this move gets us to destination
                current_to_dest = haversine_distance(current_lat, current_lng, dest_lat, dest_lng)
                next_to_dest = haversine_distance(next_lat, next_lng, dest_lat, dest_lng)
                progress_score = max(0, current_to_dest - next_to_dest) * 0.8  # Weight progress
                
                # Score considers both distance and progress toward destination
                score = segment_distance - progress_score
                
                if score < best_score:
                    best_score = score
                    best_next = next_idx
            
            if best_next is not None:
                total_distance += distances[current][best_next]
                path.append(best_next)
                current = best_next
                unvisited_copy.remove(best_next)
            else:
                # Fallback if no good option found
                next_idx = min(unvisited_copy, key=lambda x: distances[current][x])
                total_distance += distances[current][next_idx]
                path.append(next_idx)
                current = next_idx
                unvisited_copy.remove(next_idx)
        
        # Add distance from last waypoint to destination
        if destination:
            total_distance += haversine_distance(
                destination[0], destination[1],
                waypoints[current][0], waypoints[current][1]
            )
        
        if total_distance < best_total_distance:
            best_total_distance = total_distance
            best_path = path
    
    return best_path if best_path is not None else list(range(n))


def astar_destination_optimization(waypoints, distances, start_point, destination):
    """
    A* optimization that considers start->waypoints->destination path cost,
    not a traditional TSP tour.
    """
    import heapq
    from math import inf
    
    n = len(waypoints)
    if n <= 2:
        return list(range(n))
    
    def heuristic(visited, current_waypoint, path_cost):
        """Heuristic: estimate cost to complete path to destination"""
        remaining = set(range(n)) - visited
        if not remaining:
            # Add final distance to destination
            if destination and current_waypoint is not None:
                final_dist = haversine_distance(
                    destination[0], destination[1],
                    waypoints[current_waypoint][0], waypoints[current_waypoint][1]
                )
                return final_dist
            return 0
        
        # Estimate: min cost through remaining points to destination
        min_cost = inf
        for remaining_idx in remaining:
            cost_to_dest = haversine_distance(
                waypoints[remaining_idx][0], waypoints[remaining_idx][1],
                destination[0], destination[1]
            ) if destination else 0
            if destination and current_waypoint is not None:
                cost_from_current = distances[current_waypoint][remaining_idx]
                total_cost = cost_from_current + cost_to_dest
                min_cost = min(min_cost, total_cost)
        
        return min_cost if min_cost != inf else 0
    
    # Start A* search
    # State: (visited_set, current_waypoint, path, g_cost)
    start_state = (frozenset(), None, [], 0)  # Start with no waypoints visited
    heap = [(0, start_state)]  # (f_cost, state)
    visited = set()
    
    while heap:
        f_cost, (visited_set, current_waypoint, path, g_cost) = heapq.heappop(heap)
        
        # Check if we've visited all waypoints
        if len(visited_set) == n:
            # Path is complete, add final distance to destination
            final_cost = g_cost
            if destination and current_waypoint is not None:
                final_cost += haversine_distance(
                    destination[0], destination[1],
                    waypoints[current_waypoint][0], waypoints[current_waypoint][1]
                )
            return path
        
        # Skip if we've seen this state before
        state_key = (current_waypoint, visited_set)
        if state_key in visited:
            continue
        visited.add(state_key)
        
        # Explore all unvisited waypoints
        for next_waypoint in range(n):
            if next_waypoint not in visited_set:
                new_visited = visited_set | {next_waypoint}
                new_path = path + [next_waypoint]
                
                # Calculate g_cost: distance to this waypoint
                segment_cost = 0
                if current_waypoint is not None:
                    segment_cost = distances[current_waypoint][next_waypoint]
                elif start_point:
                    segment_cost = haversine_distance(
                        start_point[0], start_point[1],
                        waypoints[next_waypoint][0], waypoints[next_waypoint][1]
                    )
                
                new_g_cost = g_cost + segment_cost
                
                # Calculate heuristic
                h_cost = heuristic(new_visited, next_waypoint, new_g_cost)
                f_cost = new_g_cost + h_cost
                
                heapq.heappush(heap, (f_cost, (new_visited, next_waypoint, new_path, new_g_cost)))
    
    # Fallback to greedy approach
    return greedy_destination_optimization(waypoints, distances, start_point, destination)


def login_required(view_func):
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            # Check if this is an API request
            if request.path.startswith('/api/'):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    wrapped.__name__ = view_func.__name__
    return wrapped


def register_routes(app: Flask) -> None:
    @app.route("/")
    def index():
        if session.get("user_id"):
            return redirect(url_for("map_view"))
        return render_template("splash.html")

    # Authentication
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter_by(email=email).first()
            if user and check_password_hash(user.password_hash, password):
                session["user_id"] = user.id
                session["user_name"] = user.name
                return redirect(url_for("map_view"))
            return render_template("login.html", error="Invalid credentials")
        return render_template("login.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            preferences = request.form.get("preferences", "")

            if not name or not email or not password:
                return render_template("register.html", error="All fields are required")

            if User.query.filter_by(email=email).first():
                return render_template("register.html", error="Email already registered")

            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                preferences=preferences,
            )
            db.session.add(user)
            db.session.commit()
            session["user_id"] = user.id
            session["user_name"] = user.name
            return redirect(url_for("map_view"))
        return render_template("register.html")

    @app.route("/logout")
    def logout():
        session.clear()
        return render_template("logout.html")

    @app.route("/api/logout", methods=["POST"])
    def api_logout():
        # Used by tab-close handler to ensure the server-side session is cleared
        # Only clear session if this is an actual logout request, not navigation
        if request.headers.get('X-Logout') == '1' or not session.get("user_id"):
            session.clear()
        return ("", 204)

    # Views
    @app.route("/map")
    @login_required
    def map_view():
        return render_template("map.html", user_name=session.get("user_name"))

    @app.route("/path")
    @login_required
    def path_view():
        return render_template("path.html", user_name=session.get("user_name"))


    # APIs
    @app.route("/api/attractions")
    @login_required
    def api_attractions():
        # Enhanced list of popular Canada tourist attractions with local images and descriptions
        attractions = [
            {
                "id": 1, 
                "name": "CN Tower, Toronto", 
                "lat": 43.6426, 
                "lng": -79.3871,
                "image": "/static/images/cn-tower.jpg",
                "description": "The CN Tower is a 553.3 m-high concrete communications and observation tower in downtown Toronto. Built in 1976, it was the world's tallest free-standing structure for 32 years. The tower offers breathtaking views of Toronto and Lake Ontario from its observation decks."
            },
            {
                "id": 2, 
                "name": "Niagara Falls, ON", 
                "lat": 43.0828, 
                "lng": -79.0747,
                "image": "/static/images/niagara-falls.jpg",
                "description": "Niagara Falls is a group of three waterfalls at the southern end of Niagara Gorge, spanning the border between Ontario and New York. The falls are famous for their beauty and hydroelectric power potential. The Horseshoe Falls is the most powerful waterfall in North America."
            },
            {
                "id": 3, 
                "name": "Old Quebec, Quebec City", 
                "lat": 46.8139, 
                "lng": -71.2080,
                "image": "/static/images/old-quebec.jpg",
                "description": "Old Quebec is a historic neighborhood of Quebec City, a UNESCO World Heritage site. Founded in 1608, it's the only remaining fortified city north of Mexico. The area features cobblestone streets, 17th and 18th-century architecture, and the iconic Château Frontenac."
            },
            {
                "id": 4, 
                "name": "Banff National Park", 
                "lat": 51.4968, 
                "lng": -115.9281,
                "image": "/static/images/banff-national-park.jpg",
                "description": "Banff National Park is Canada's oldest national park, established in 1885. Located in the Rocky Mountains, it features stunning mountain landscapes, glacial lakes, and diverse wildlife. The park is home to the famous Lake Louise and Moraine Lake."
            },
            {
                "id": 5, 
                "name": "Lake Louise", 
                "lat": 51.4254, 
                "lng": -116.1773,
                "image": "/static/images/lake-louise.jpg",
                "description": "Lake Louise is a glacial lake within Banff National Park, famous for its turquoise waters and stunning mountain backdrop. The lake is named after Princess Louise Caroline Alberta and is one of the most photographed locations in Canada."
            },
            {
                "id": 6, 
                "name": "Stanley Park, Vancouver", 
                "lat": 49.3043, 
                "lng": -123.1443,
                "image": "/static/images/stanley-park.jpg",
                "description": "Stanley Park is a 405-hectare public park bordering downtown Vancouver. The park features a seawall, beaches, trails, and the Vancouver Aquarium. It's one of the largest urban parks in North America and offers stunning views of the city skyline."
            },
            {
                "id": 7, 
                "name": "Parliament Hill, Ottawa", 
                "lat": 45.4236, 
                "lng": -75.7009,
                "image": "/static/images/parliament-hill.jpg",
                "description": "Parliament Hill is the political heart of Canada, home to the Parliament of Canada. The Gothic Revival buildings include the Peace Tower and House of Commons. The site offers guided tours and the famous Changing of the Guard ceremony during summer."
            },
            {
                "id": 8, 
                "name": "Peggy's Cove, NS", 
                "lat": 44.4939, 
                "lng": -63.9150,
                "image": "/static/images/peggys-cove.jpg",
                "description": "Peggy's Cove is a small rural community known for its picturesque lighthouse and granite rock formations. The iconic red and white lighthouse sits on massive granite rocks, making it one of the most photographed lighthouses in the world."
            },
            {
                "id": 9, 
                "name": "Gros Morne National Park", 
                "lat": 49.6493, 
                "lng": -57.7557,
                "image": "/static/images/gros-morne.jpg",
                "description": "Gros Morne National Park is a UNESCO World Heritage site in Newfoundland. The park showcases some of the world's best examples of plate tectonics and continental drift. It features fjords, mountains, and unique geological formations."
            },
            {
                "id": 10, 
                "name": "Hopewell Rocks, NB", 
                "lat": 45.8167, 
                "lng": -64.5833,
                "image": "/static/images/hopewell-rocks.jpg",
                "description": "The Hopewell Rocks are flowerpot rocks and sea caves located on the shores of the Bay of Fundy. These unique rock formations are shaped by the world's highest tides, which can reach up to 16 meters. Visitors can walk on the ocean floor during low tide."
            },
        ]
        return jsonify({"data": attractions})

    @app.route("/api/route", methods=["POST"])
    @login_required
    def api_route():
        payload = request.get_json(silent=True) or {}
        places = payload.get("places", [])
        name = payload.get("name", "My Trip")
        optimize_order = bool(payload.get("optimizeOrder", True))
        start_name = payload.get("start_name")  # expects a string place name
        destination_name = payload.get("destination_name")  # expects a string place name
        trip_type = payload.get("tripType", "oneway")  # "oneway" or "round"

        if not places or len(places) < 2:
            return abort(400, description="At least two places required")

        # Normalize points from selected places
        points = [(float(p["lat"]), float(p["lng"])) for p in places]
        
        # Handle start point
        start_point = None
        if start_name:
            # Geocode the start name using Nominatim
            import requests
            geocode_url = f"https://nominatim.openstreetmap.org/search?q={start_name}&format=json&limit=1"
            try:
                resp = requests.get(geocode_url, headers={"User-Agent": "SmartTouristPlanner/1.0"}, timeout=5)
                data = resp.json()
                if resp.status_code == 200 and data:
                    lat = float(data[0]["lat"])
                    lng = float(data[0]["lon"])
                    start_point = (lat, lng)
                    # Add start point to the beginning
                    points = [start_point] + points
                    places = [{"lat": lat, "lng": lng, "name": start_name}] + places
                else:
                    print(f"Geocoding failed for '{start_name}', using places only.")
            except Exception as e:
                print(f"Geocoding error for '{start_name}': {e}")
        
        # Handle destination point for one-way trips
        destination_point = None
        if trip_type == "oneway" and destination_name and destination_name != start_name:
            # Geocode the destination name
            geocode_url = f"https://nominatim.openstreetmap.org/search?q={destination_name}&format=json&limit=1"
            try:
                resp = requests.get(geocode_url, headers={"User-Agent": "SmartTouristPlanner/1.0"}, timeout=5)
                data = resp.json()
                if resp.status_code == 200 and data:
                    lat = float(data[0]["lat"])
                    lng = float(data[0]["lon"])
                    destination_point = (lat, lng)
                    # Add destination point to the end
                    points.append(destination_point)
                    places.append({"lat": lat, "lng": lng, "name": destination_name})
                else:
                    print(f"Geocoding failed for '{destination_name}', using places only.")
            except Exception as e:
                print(f"Geocoding error for '{destination_name}': {e}")
        elif trip_type == "round" and start_point:
            # For round trip, we'll add the return to start in the optimization logic
            # Don't add duplicate start point here
            pass

        # Use A* TSP optimization for optimal path
        ordered_idx = list(range(len(points)))
        if optimize_order and len(points) > 2:
            try:
                # Limit optimization for performance - A* can be slow with many points
                if len(points) > 8:
                    print(f"Too many points ({len(points)}) for A* optimization, using nearest neighbor")
                    ordered_idx = nearest_neighbor_optimization(points)
                    # For round trips with many points, ensure return to start
                    if trip_type == "round" and ordered_idx and ordered_idx[-1] != 0:
                        ordered_idx.append(0)
                else:
                    if trip_type == "round":
                        # For round trips, optimize all points and ensure we return to start
                        ordered_idx = astar_tsp_optimization(points)
                        # Ensure we start at index 0 and return to start
                        if ordered_idx and ordered_idx[0] != 0:
                            # Rotate the list to start with index 0
                            start_pos = ordered_idx.index(0)
                            ordered_idx = ordered_idx[start_pos:] + ordered_idx[:start_pos]
                        # Always add return to start for round trips
                        if ordered_idx and (len(ordered_idx) == 1 or ordered_idx[-1] != 0):
                            ordered_idx.append(0)
                    else:
                        # For one-way trips, optimize middle points considering the destination constraint
                        if len(points) > 3:  # start + attractions + end
                            middle_points = points[1:-1]  # exclude start and end points
                            final_destination = points[-1]  # The final destination point
                            
                            if middle_points and len(middle_points) <= 6:  # Limit middle points for A*
                                # Optimize middle points with nearest neighbor approach considering destination
                                middle_ordered_idx = optimize_waypoints_for_destination(
                                    middle_points, final_destination, start_point=points[0]
                                )
                                # Reconstruct full path: start + optimized middle + end
                                ordered_idx = [0] + [i + 1 for i in middle_ordered_idx] + [len(points) - 1]
                            else:
                                # Use improved nearest neighbor for middle points if too many
                                middle_ordered_idx = optimize_waypoints_for_destination(
                                    middle_points, final_destination, start_point=points[0], use_fallback=True
                                )
                                ordered_idx = [0] + [i + 1 for i in middle_ordered_idx] + [len(points) - 1]
                        else:
                            ordered_idx = list(range(len(points)))
                print(f"Used optimization for {len(points)} places ({trip_type} trip)")
            except Exception as e:
                print(f"Optimization failed: {e}, using original order")
                ordered_idx = list(range(len(points)))
                # For round trips, always add return to start
                if trip_type == "round":
                    if not ordered_idx or ordered_idx[-1] != 0:
                        ordered_idx.append(0)

        # Build ordered points and places, handling round trip return
        ordered_points = []
        ordered_places = []
        
        for i, idx in enumerate(ordered_idx):
            if idx < len(points):  # Valid index
                ordered_points.append(points[idx])
                if trip_type == "round" and idx == 0 and i == len(ordered_idx) - 1:
                    # This is the return to start for round trip
                    return_place = places[0].copy()
                    return_place["name"] = f"Return to {places[0]['name']}"
                    ordered_places.append(return_place)
                else:
                    ordered_places.append(places[idx])

        # Use OSRM API for road routing between each segment
        import requests
        segments_coords = []
        segment_distances_km = []
        print("Using OSRM road routing for segments")
        for i in range(len(ordered_points) - 1):
            o_lat, o_lng = ordered_points[i]
            d_lat, d_lng = ordered_points[i + 1]
            # OSRM expects lon,lat
            url = f"http://router.project-osrm.org/route/v1/driving/{o_lng},{o_lat};{d_lng},{d_lat}?overview=full&geometries=geojson"
            try:
                resp = requests.get(url, timeout=5)
                data = resp.json()
                valid_route = (
                    resp.status_code == 200 and
                    "routes" in data and
                    data["routes"] and
                    data["routes"][0].get("distance", 0) > 0 and
                    data["routes"][0].get("geometry", {}).get("coordinates")
                )
                if valid_route:
                    route = data["routes"][0]
                    coords = [(lat, lng) for lng, lat in route["geometry"]["coordinates"]]
                    segments_coords.append(coords)
                    segment_distances_km.append(round(route["distance"] / 1000, 3))
                else:
                    # fallback to straight line if no valid road route
                    coords = [(o_lat, o_lng), (d_lat, d_lng)]
                    segments_coords.append(coords)
                    from math import radians, sin, cos, asin, sqrt
                    dlat = radians(d_lat - o_lat)
                    dlon = radians(d_lng - o_lng)
                    a = sin(dlat / 2) ** 2 + cos(radians(o_lat)) * cos(radians(d_lat)) * sin(dlon / 2) ** 2
                    c = 2 * asin(sqrt(a))
                    distance_km = 6371.0088 * c
                    segment_distances_km.append(round(distance_km, 3))
            except Exception as e:
                print(f"OSRM routing failed: {e}")
                coords = [(o_lat, o_lng), (d_lat, d_lng)]
                segments_coords.append(coords)
                from math import radians, sin, cos, asin, sqrt
                dlat = radians(d_lat - o_lat)
                dlon = radians(d_lng - o_lng)
                a = sin(dlat / 2) ** 2 + cos(radians(o_lat)) * cos(radians(d_lat)) * sin(dlon / 2) ** 2
                c = 2 * asin(sqrt(a))
                distance_km = 6371.0088 * c
                segment_distances_km.append(round(distance_km, 3))

        total_km = round(sum(segment_distances_km), 3)

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "MultiLineString",
                "coordinates": [
                    [(lng, lat) for lat, lng in line] for line in segments_coords
                ],
            },
            "properties": {
                "segmentDistancesKm": segment_distances_km,
                "totalDistanceKm": total_km,
            },
        }

        # Save itinerary
        user_id = session.get("user_id")
        itinerary = Itinerary(
            user_id=user_id,
            name=name,
            places=json.dumps(ordered_places),
            route_geojson=json.dumps(feature),
            segment_distances_km=json.dumps(segment_distances_km),
            total_distance_km=feature["properties"]["totalDistanceKm"],
        )
        db.session.add(itinerary)
        db.session.commit()

        return jsonify({
            "feature": feature,
            "orderedPlaces": ordered_places,
            "itineraryId": itinerary.id,
        })

    @app.route("/api/save-route", methods=["POST"])
    @login_required
    def api_save_route():
        payload = request.get_json(silent=True) or {}
        name = payload.get("name", "My Saved Route")
        places = payload.get("places", [])
        route_details = payload.get("routeDetails", [])
        
        if not places:
            return jsonify({"error": "No places provided"}), 400
        
        user_id = session.get("user_id")
        
        # Create a new itinerary record
        itinerary = Itinerary(
            user_id=user_id,
            name=name,
            places=json.dumps(places),
            route_geojson=json.dumps({"type": "Feature", "geometry": {"type": "LineString", "coordinates": []}}),
            segment_distances_km=json.dumps([]),
            total_distance_km=0.0,
        )
        
        try:
            db.session.add(itinerary)
            db.session.commit()
            return jsonify({"success": True, "itineraryId": itinerary.id, "message": "Route saved successfully"})
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": f"Failed to save route: {str(e)}"}), 500



app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)


