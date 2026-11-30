import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import { useEffect } from 'react';
import { MapContainer, Marker, Popup, TileLayer, useMapEvents } from 'react-leaflet';
import { Link } from 'react-router-dom';
import type { Intent } from '../api/client';
import { CATEGORY_ICON, STATE_INFO } from '../lib/states';

export const DEFAULT_CENTER: [number, number] = [12.9738, 77.6409];

const TILE_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

function pin(intent: Intent) {
  const tone = STATE_INFO[intent.state].tone;
  return L.divIcon({
    className: '',
    html: `<div class="map-pin tone-${tone}"><span>${CATEGORY_ICON[intent.structured_intent.category ?? 'other']}</span></div>`,
    iconSize: [34, 34],
    iconAnchor: [17, 34],
    popupAnchor: [0, -30],
  });
}

const located = (i: Intent) => i.structured_intent.location?.latitude != null && i.structured_intent.location?.longitude != null;

export function IntentMap({ intents, height = 420, zoom = 14 }: { intents: Intent[]; height?: number; zoom?: number }) {
  const points = intents.filter(located);
  const center: [number, number] = points.length
    ? [points[0].structured_intent.location!.latitude!, points[0].structured_intent.location!.longitude!]
    : DEFAULT_CENTER;
  return (
    <MapContainer center={center} zoom={zoom} style={{ height }} className="map" scrollWheelZoom={false}>
      <TileLayer url={TILE_URL} attribution={ATTRIBUTION} />
      {points.map((i) => (
        <Marker key={i.id} position={[i.structured_intent.location!.latitude!, i.structured_intent.location!.longitude!]} icon={pin(i)}>
          <Popup>
            <strong>{i.title}</strong>
            <br />
            {STATE_INFO[i.state].label}
            <br />
            <Link to={`/intents/${i.id}`}>Open →</Link>
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}

const pickerIcon = L.divIcon({
  className: '',
  html: '<div class="map-pin tone-info"><span>📍</span></div>',
  iconSize: [34, 34],
  iconAnchor: [17, 34],
});

function ClickToPick({ onPick, lat, lng }: { onPick: (lat: number, lng: number) => void; lat?: number | null; lng?: number | null }) {
  const map = useMapEvents({ click: (e) => onPick(e.latlng.lat, e.latlng.lng) });
  useEffect(() => {
    if (lat != null && lng != null && !map.getBounds().contains([lat, lng])) map.setView([lat, lng]);
  }, [lat, lng, map]);
  return null;
}

export function PinPicker({ value, onChange, height = 220 }: {
  value: { latitude?: number | null; longitude?: number | null };
  onChange: (lat: number, lng: number) => void;
  height?: number;
}) {
  const has = value.latitude != null && value.longitude != null;
  const center: [number, number] = has ? [value.latitude!, value.longitude!] : DEFAULT_CENTER;
  return (
    <div className="pin-picker">
      <MapContainer center={center} zoom={15} style={{ height }} className="map" scrollWheelZoom={false}>
        <TileLayer url={TILE_URL} attribution={ATTRIBUTION} />
        <ClickToPick onPick={onChange} lat={value.latitude} lng={value.longitude} />
        {has && <Marker position={[value.latitude!, value.longitude!]} icon={pickerIcon} />}
      </MapContainer>
      <div className="pin-picker-foot">
        <small className="muted">{has ? `${value.latitude!.toFixed(5)}, ${value.longitude!.toFixed(5)}` : 'Tap the map to drop a pin'}</small>
        <button
          type="button"
          className="ghost small"
          onClick={() => navigator.geolocation?.getCurrentPosition((p) => onChange(p.coords.latitude, p.coords.longitude))}
        >
          Use my location
        </button>
      </div>
    </div>
  );
}
