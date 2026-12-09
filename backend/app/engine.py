import json, math, re, uuid
from datetime import datetime, timezone
import networkx as nx
from .db import connect
from .config import DEMO_LATITUDE, DEMO_LONGITUDE

RESOURCE_MAP = {
 "water": ("drinking_water", "litres"), "drinking water": ("drinking_water", "litres"),
 "food": ("food_packets", "packets"), "medical": ("medical_kit", "kits"),
 "ambulance": ("ambulance", "vehicles"), "boat": ("rescue_boat", "boats"),
 "blanket": ("blankets", "units"), "shelter": ("shelter_capacity", "people"),
}

# A deliberately small, synthetic local graph. Coordinates and edges are illustrative, not road data.
NODES = {
 "C": (16.5062,80.6480), "N": (16.5250,80.6500), "E": (16.5060,80.6750),
 "S": (16.4850,80.6500), "W": (16.5060,80.6200), "NE": (16.5250,80.6750),
 "SE": (16.4850,80.6750), "NW": (16.5250,80.6200), "SW": (16.4850,80.6200),
 "F1": (16.5150,80.6350), "F2": (16.4950,80.6650), "F3": (16.5300,80.6600)
}
EDGES = [
 ("C","N",3.0,5.0),("C","E",3.2,6.0),("C","S",2.8,5.0),("C","W",3.0,5.0),
 ("N","NE",2.4,4.0),("NE","E",2.5,4.5),("E","SE",2.4,4.0),("SE","S",2.5,4.5),
 ("S","SW",2.4,4.0),("SW","W",2.5,4.5),("W","NW",2.4,4.0),("NW","N",2.5,4.5),
 ("F1","W",1.4,3.0),("F1","C",1.8,3.5),("F2","E",1.5,3.0),("F2","S",1.8,3.5),
 ("F3","NE",1.2,2.5),("F3","N",1.8,3.5),("F1","NW",2.0,4.0),("F2","SE",2.0,4.0)
]

DEMO_BOUNDS = (16.45, 16.56, 80.58, 80.72)
def in_demo_region(lat,lon):
    south,north,west,east=DEMO_BOUNDS
    return south<=lat<=north and west<=lon<=east

def now(): return datetime.now(timezone.utc).isoformat()
def uid(prefix): return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"
def log(agent, message, status="COMPLETED", incident_id=None, mission_id=None, payload=None, event_type="AGENT_ACTION"):
    with connect() as c:
        c.execute("INSERT INTO agent_events(incident_id,mission_id,agent_name,event_type,execution_status,message,structured_payload,created_at) VALUES(?,?,?,?,?,?,?,?)",
          (incident_id,mission_id,agent,event_type,status,message,json.dumps(payload or {}),now()))

def build_graph():
    g=nx.Graph()
    for n,(lat,lon) in NODES.items(): g.add_node(n,lat=lat,lon=lon)
    with connect() as c:
        blocked={r[0] for r in c.execute("SELECT affected_edge_id FROM hazards WHERE status='ACTIVE'")}
    for a,b,km,minutes in EDGES:
        edge=f"{a}-{b}"
        if edge in blocked or f"{b}-{a}" in blocked: continue
        g.add_edge(a,b,edge_id=edge,distance=km,minutes=minutes,cost=minutes)
    return g

def nearest_node(lat,lon):
    return min(NODES, key=lambda n: haversine(lat,lon,*NODES[n]))
def haversine(a,b,c,d):
    r=6371; p1,p2=math.radians(a),math.radians(c); dp=math.radians(c-a); dl=math.radians(d-b)
    x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(math.sqrt(x))
def route_between(origin, destination):
    g=build_graph(); a=nearest_node(*origin); b=nearest_node(*destination)
    try: path=nx.shortest_path(g,a,b,weight="cost")
    except (nx.NetworkXNoPath,nx.NodeNotFound): return None
    coords=[[NODES[n][1],NODES[n][0]] for n in path]
    dist=sum(g[u][v]["distance"] for u,v in zip(path,path[1:]))
    mins=sum(g[u][v]["minutes"] for u,v in zip(path,path[1:]))
    return {"path":path,"coordinates":coords,"distance_km":round(dist,2),"duration_min":round(mins,1),"edge_ids":[g[u][v]["edge_id"] for u,v in zip(path,path[1:])],"source":"synthetic_networkx_graph"}

def understand(text):
    s=text.lower(); typ="unknown"
    multilingual_types=[
      ("flood","flood"),("వరద","flood"),("बाढ़","flood"),
      ("fire","fire"),("అగ్ని","fire"),("आग","fire"),
      ("accident","road_accident"),("ప్రమాదం","road_accident"),("दुर्घटना","road_accident"),
      ("cyclone","cyclone"),("తుఫాను","cyclone"),("चक्रवात","cyclone"),("storm","cyclone"),
      ("injur","medical_emergency"),("medical","medical_emergency"),("గాయ","medical_emergency"),("घायल","medical_emergency"),
      ("water shortage","drinking_water_shortage"),("నీటి కొరత","drinking_water_shortage"),("पानी की कमी","drinking_water_shortage"),
      ("food shortage","food_shortage"),("ఆహార కొరత","food_shortage"),("भोजन की कमी","food_shortage")]
    for word,kind in multilingual_types:
        if word in s: typ=kind; break
    affected=re.search(r"(\d+)\s*(?:people|persons|individuals|మంది|ప్రజలు|लोग|व्यक्ति)",s)
    injured=re.search(r"(\d+)\s*(?:(?:people|persons|వ్యక్తులు|మంది|लोग)\s*)?(?:injur|గాయ|घायल)",s)
    trapped=any(w in s for w in ["stranded","trapped","stuck","చిక్కుకున్నారు","చిక్కుకున్న","फँसे","फंसे"])
    immediate=any(w in s for w in ["urgent","urgently","life threatening","danger","trapped","stranded","అత్యవసరం","వెంటనే","ప్రమాదం","तुरंत","तत्काल","खतरा","फँसे","फंसे"])
    req=[]
    multilingual_resources={
      "నీరు":("drinking_water","litres"),"తాగునీరు":("drinking_water","litres"),"पानी":("drinking_water","litres"),
      "ఆహారం":("food_packets","packets"),"भोजन":("food_packets","packets"),
      "వైద్య":("medical_kit","kits"),"మెడికల్":("medical_kit","kits"),"दवा":("medical_kit","kits"),"चिकित्सा":("medical_kit","kits"),
      "పడవ":("rescue_boat","boats"),"नाव":("rescue_boat","boats"),
      "దుప్పట్లు":("blankets","units"),"कंबल":("blankets","units"),
      "ఆశ్రయం":("shelter_capacity","people"),"आश्रय":("shelter_capacity","people")}
    resource_terms={**RESOURCE_MAP,**multilingual_resources}
    for term,(resource,unit) in resource_terms.items():
        if term in s and resource not in [x["resource_type"] for x in req]:
            req.append({"resource_type":resource,"quantity":None,"unit":unit,"basis":"explicitly_requested"})
    suggested=[]
    if typ=="flood": suggested=["rescue_boat","drinking_water","medical_kit"]
    elif typ in ("fire","road_accident"): suggested=["ambulance","medical_kit"]
    if not req and suggested: req=[{"resource_type":x,"quantity":None,"unit":"units","basis":"suggested_requires_review"} for x in suggested[:2]]
    missing=[]
    if not affected: missing.append("Number of affected people")
    if not any(x["resource_type"]=="drinking_water" for x in req) and typ=="flood": missing.append("Specific drinking water quantity")
    if "exact" not in s: missing.append("Precise incident location confirmation")
    return {"emergency_type":typ,"summary":text[:240],"reported_facts":{"affected_people":int(affected.group(1)) if affected else None,"injured_people":int(injured.group(1)) if injured else None,"people_trapped":trapped,"immediate_threat_reported":immediate},"requested_resources":req,"suggested_assistance_categories":suggested,"missing_information":missing,"requires_human_review":True,"analysis_source":"deterministic_fallback"}

def priority(analysis):
    f=analysis["reported_facts"]
    if f["immediate_threat_reported"] or (f["injured_people"] or 0)>0: return "P1","Reported immediate threat or injuries; operator must verify."
    if (f["affected_people"] or 0)>=100: return "P2","Large reported affected population; verify scope and urgency."
    if (f["affected_people"] or 0)>0: return "P3","Affected people reported; further assessment required."
    return "REVIEW","Insufficient verified information for priority assignment."

def seed():
    stamp=now()
    facilities=[
      ("WH-A","Demo Relief Warehouse A","warehouse",16.515,80.635),("WH-B","Demo Relief Warehouse B","warehouse",16.495,80.665),
      ("WH-C","Demo Relief Warehouse C","warehouse",16.530,80.660),("WH-D","Demo Relief Warehouse D","warehouse",16.485,80.620),
      ("WH-E","Demo Relief Warehouse E","warehouse",16.525,80.650),
      ("MED-A","Demo Medical Centre A","hospital",16.510,80.642),("MED-B","Demo Medical Centre B","hospital",16.490,80.668),
      ("MED-C","Demo Medical Centre C","hospital",16.528,80.662),
      ("SH-A","Demo Shelter A","shelter",16.520,80.625),("SH-B","Demo Shelter B","shelter",16.488,80.655),
      ("SH-C","Demo Shelter C","shelter",16.532,80.675),("SH-D","Demo Shelter D","shelter",16.480,80.630)]
    stocks={"WH-A":{"drinking_water":1200,"food_packets":500,"medical_kit":35,"blankets":180},"WH-B":{"drinking_water":900,"food_packets":650,"medical_kit":50,"blankets":240},"WH-C":{"drinking_water":1500,"food_packets":300,"medical_kit":25,"blankets":100},"WH-D":{"drinking_water":700,"food_packets":400,"medical_kit":40,"blankets":160},"WH-E":{"drinking_water":1000,"food_packets":550,"medical_kit":30,"blankets":200}}
    with connect() as c:
      if c.execute("SELECT COUNT(*) FROM facilities").fetchone()[0]: return
      for fid,name,kind,lat,lon in facilities:
        c.execute("INSERT INTO facilities VALUES(?,?,?,?,?,?,?,?,?)",(fid,name,kind,lat,lon,"OPERATIONAL","UNVERIFIED","SYNTHETIC_DEMO",stamp))
      for fid,items in stocks.items():
        for resource,q in items.items(): c.execute("INSERT INTO inventory(facility_id,resource_type,total_quantity,reserved_quantity,unit) VALUES(?,?,?,0,?)",(fid,resource,q,"litres" if resource=="drinking_water" else "packets" if resource=="food_packets" else "kits" if resource=="medical_kit" else "units"))
      for i in range(12):
        fid=f"WH-{chr(65+(i%5))}"; lat,lon=facilities[i%5][3:5]
        vtype="truck" if i%3==0 else "ambulance" if i%3==1 else "boat"
        c.execute("INSERT INTO vehicles VALUES(?,?,?,?,?,?,?,?,?,?,?)",(f"V{i+1:02d}",f"Demo Vehicle {i+1:02d}",vtype,fid,lat,lon,1000 if vtype=="truck" else 4 if vtype=="ambulance" else 8,"kg" if vtype=="truck" else "people","AVAILABLE",None,stamp))
      # Seed only demo reference reports, not real incidents.
      for i in range(3):
        iid=f"DEMO-{i+1:03d}"
        c.execute("INSERT INTO incidents(id,original_description,emergency_type,latitude,longitude,priority,priority_reason,evidence_status,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(iid,"Synthetic demonstration incident record","flood",16.50+i*.005,80.65,"P3","Synthetic seed data","UNVERIFIED","RECEIVED",stamp,stamp))
    log("SeedService","Inserted synthetic facilities, inventory, vehicles and sample incidents.",payload={"facilities":12,"vehicles":12})

def dashboard():
    with connect() as c:
      q=lambda sql: c.execute(sql).fetchone()[0]
      return {"active_incidents":q("SELECT COUNT(*) FROM incidents WHERE status NOT IN ('RESOLVED','CANCELLED')"),"critical_incidents":q("SELECT COUNT(*) FROM incidents WHERE priority='P1' AND status NOT IN ('RESOLVED','CANCELLED')"),"active_missions":q("SELECT COUNT(*) FROM missions WHERE status IN ('APPROVED','DISPATCHED','IN_TRANSIT','ARRIVED','PAUSED','REPLANNING','BLOCKED')"),"available_vehicles":q("SELECT COUNT(*) FROM vehicles WHERE operational_status='AVAILABLE'"),"pending_approvals":q("SELECT COUNT(*) FROM missions WHERE status='PROPOSED'"),"fulfilled_requirements":q("SELECT COUNT(*) FROM requirements WHERE requested_quantity IS NOT NULL AND delivered_quantity>=requested_quantity")}
