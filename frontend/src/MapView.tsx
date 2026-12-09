import {MapContainer,TileLayer,CircleMarker,Popup,Polyline,ZoomControl} from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
type Row=Record<string,any>;
export default function MapView({facilities,incidents,vehicles,missions}:{facilities:Row[],incidents:Row[],vehicles:Row[],missions:Row[]}){
 return <MapContainer center={[16.5062,80.6480]} zoom={12} zoomControl={false} scrollWheelZoom className="leafletmap">
  <ZoomControl position="bottomright"/>
  <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
  {facilities.map(f=><CircleMarker key={f.id} center={[f.latitude,f.longitude]} radius={7} pathOptions={{color:'#2dd4bf',fillColor:'#0f766e',fillOpacity:.9,weight:2}}><Popup><b>{f.name}</b><br/>{f.facility_type}<br/>Synthetic · Unverified</Popup></CircleMarker>)}
  {incidents.filter(i=>!['RESOLVED','CANCELLED'].includes(i.status)).map(i=><CircleMarker key={i.id} center={[i.latitude,i.longitude]} radius={9} pathOptions={{color:'#fca5a5',fillColor:'#dc2626',fillOpacity:.9,weight:2}}><Popup><b>{i.id}</b><br/>{i.emergency_type}<br/>Priority: {i.priority}<br/>{i.status}</Popup></CircleMarker>)}
  {vehicles.map(v=><CircleMarker key={v.id} center={[v.latitude,v.longitude]} radius={5} pathOptions={{color:'#bfdbfe',fillColor:'#2563eb',fillOpacity:.95,weight:1}}><Popup><b>{v.name}</b><br/>{v.vehicle_type} · {v.operational_status}</Popup></CircleMarker>)}
  {missions.filter(m=>m.route_geometry?.coordinates?.length>1).map(m=><Polyline key={`${m.id}-${m.route_revision}`} positions={m.route_geometry.coordinates.map((c:number[])=>[c[1],c[0]] as [number,number])} pathOptions={{color:m.status==='BLOCKED'?'#ef4444':'#a78bfa',weight:4,opacity:.9,dashArray:m.status==='BLOCKED'?'7 8':undefined}}><Popup><b>{m.id}</b><br/>Route revision {m.route_revision}<br/>{m.status}<br/>Source: {m.route_source}</Popup></Polyline>)}
 </MapContainer>
}
