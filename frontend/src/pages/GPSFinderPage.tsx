import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import { Camera, Crosshair, ExternalLink, Loader2, MapPin, Navigation } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, PageHeader, StatusBadge } from '../components/Common';

const DISTRICT_PRESETS = [
  { name: 'Bengaluru Urban', lat: 12.9716, lon: 77.5946 },
  { name: 'Kalaburagi', lat: 17.3297, lon: 76.8343 },
  { name: 'Mysuru', lat: 12.2958, lon: 76.6394 },
  { name: 'Mangaluru', lat: 12.9141, lon: 74.8560 },
  { name: 'Hubballi-Dharwad', lat: 15.3647, lon: 75.1240 },
  { name: 'Belagavi', lat: 15.8497, lon: 74.4977 },
];

export function GPSFinderPage() {
  const mapDivRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.CircleMarker | null>(null);
  const circleRef = useRef<L.Circle | null>(null);

  const [lat, setLat] = useState('17.3297');
  const [lon, setLon] = useState('76.8343');
  const [accuracy, setAccuracy] = useState<number | null>(null);
  const [method, setMethod] = useState('map_pin');
  const [locating, setLocating] = useState(false);
  const [locatingMsg, setLocatingMsg] = useState('');
  const [imgBusy, setImgBusy] = useState(false);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [exifInfo, setExifInfo] = useState<any>(null);
  const [result, setResult] = useState<any>(null);
  const [identifying, setIdentifying] = useState(false);
  const [observations, setObservations] = useState<any[]>([]);
  const [consentSave, setConsentSave] = useState(true);

  const loadObs = () => {
    apiFetch<{ observations: any[] }>('/gps/observations')
      .then((r) => setObservations(r.observations))
      .catch(() => {});
  };

  useEffect(() => {
    loadObs();
    if (!mapDivRef.current || mapRef.current) return;
    const map = L.map(mapDivRef.current).setView([15.3173, 75.7139], 7);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    const m = L.circleMarker([17.3297, 76.8343], {
      radius: 9,
      color: '#1e3a5f',
      fillColor: '#c99b2e',
      fillOpacity: 0.95,
      weight: 2,
    }).addTo(map);
    markerRef.current = m;
    map.on('click', (e: L.LeafletMouseEvent) => {
      const nLat = e.latlng.lat.toFixed(6);
      const nLon = e.latlng.lng.toFixed(6);
      setLat(nLat);
      setLon(nLon);
      setAccuracy(null);
      setMethod('map_pin');
      m.setLatLng(e.latlng);
      if (circleRef.current) {
        circleRef.current.remove();
        circleRef.current = null;
      }
    });
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  const moveMarker = (nLat: number, nLon: number, accMeters?: number | null, zoom = 14) => {
    if (mapRef.current && markerRef.current) {
      markerRef.current.setLatLng([nLat, nLon]);
      if (circleRef.current) {
        circleRef.current.remove();
        circleRef.current = null;
      }
      if (accMeters && accMeters > 0) {
        circleRef.current = L.circle([nLat, nLon], {
          radius: Math.min(accMeters, 2000),
          color: '#1e3a5f',
          fillColor: '#396296',
          fillOpacity: 0.14,
          weight: 1,
        }).addTo(mapRef.current);
      }
      mapRef.current.setView([nLat, nLon], zoom);
    }
  };

  const runIdentify = async (nLat: number, nLon: number, inputMethod: string, accMeters?: number | null) => {
    if (isNaN(nLat) || isNaN(nLon)) return;
    setIdentifying(true);
    moveMarker(nLat, nLon, accMeters);
    try {
      const res = await apiFetch<any>('/gps/identify', {
        method: 'POST',
        body: JSON.stringify({
          input_method: inputMethod,
          latitude: nLat,
          longitude: nLon,
          accuracy_meters: accMeters ?? null,
          save_observation: consentSave,
        }),
      });
      setResult(res);
      loadObs();
    } catch (e: any) {
      setLocatingMsg(`Lookup failed: ${e.message}`);
    } finally {
      setIdentifying(false);
    }
  };

  const useBrowserGPS = () => {
    if (!navigator.geolocation) {
      setLocatingMsg('Browser geolocation is unavailable in this browser. Click the map or pick a Karnataka district below.');
      return;
    }
    setLocating(true);
    setLocatingMsg('Requesting your current location from browser...');
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const nLat = Number(pos.coords.latitude.toFixed(6));
        const nLon = Number(pos.coords.longitude.toFixed(6));
        const acc = Math.round(pos.coords.accuracy);
        setLat(String(nLat));
        setLon(String(nLon));
        setAccuracy(acc);
        setMethod('browser_gps');
        setLocating(false);
        setLocatingMsg(`Location detected (±${acc} m accuracy). Identifying locality...`);
        await runIdentify(nLat, nLon, 'browser_gps', acc);
      },
      (err) => {
        setLocating(false);
        const reason =
          err.code === 1
            ? 'Location permission denied. Enable location access in your browser address bar, OR click the map / select a district preset below.'
            : err.code === 2
            ? 'Location signal unavailable (common on desktop PCs without GPS). Click the map or select a district preset below.'
            : 'Location request timed out. Try clicking the map or entering latitude/longitude manually.';
        setLocatingMsg(reason);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  };

  const handleImageUpload = async (file: File) => {
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoPreview(URL.createObjectURL(file));
    setImgBusy(true);
    setExifInfo(null);
    setLocatingMsg('Reading EXIF GPS metadata & running Gemini Vision clue analysis...');
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiFetch<any>('/gps/extract-exif', { method: 'POST', body: fd });
      setExifInfo(res);
      if (res.has_gps && res.latitude != null && res.longitude != null) {
        setLat(String(res.latitude));
        setLon(String(res.longitude));
        setAccuracy(null);
        setMethod('geotagged_image');
        setLocatingMsg(`EXIF GPS found (${res.latitude}, ${res.longitude}). Pinning on map & fetching locality...`);
        await runIdentify(res.latitude, res.longitude, 'geotagged_image', null);
      } else {
        setLocatingMsg(res.note || 'No GPS EXIF found — review Gemini Vision photo clues below or drop a pin on the map.');
      }
    } catch (e: any) {
      setLocatingMsg(`Image analysis failed: ${e.message}`);
    } finally {
      setImgBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="GPS & Photo-Based Karnataka Land Identification"
        subtitle="Use live browser GPS, upload a geotagged land photo (EXIF + Gemini Vision clues), enter lat/lng, or click the interactive map."
      />

      <DisclaimerBanner tone="amber" title="Boundary & Ownership Notice">
        GPS coordinates, OpenStreetMap localities, and photo clues are <strong>NOT</strong> proof of ownership or exact boundaries. Authorized KSRSAC/Dishaank cadastral polygons are NOT connected locally, so NyayaSaathi NEVER guesses a survey number or owner name.
      </DisclaimerBanner>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 text-xs shadow-sm">
            <h2 className="text-sm font-bold text-slate-900">1. Choose Location Method</h2>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={locating}
                onClick={useBrowserGPS}
                className="inline-flex items-center gap-1.5 rounded-xl bg-navy-800 px-3.5 py-2 font-semibold text-white hover:bg-navy-900 disabled:opacity-60"
              >
                {locating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Crosshair className="h-3.5 w-3.5" />}
                {locating ? 'Locating...' : 'Identify This Land (My GPS)'}
              </button>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2 font-semibold text-slate-700 hover:bg-slate-100">
                {imgBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Camera className="h-3.5 w-3.5" />}
                {imgBusy ? 'Analyzing Photo...' : 'Upload Land Photo'}
                <input
                  type="file"
                  accept="image/*,.heic,.heif"
                  className="hidden"
                  onChange={(e) => e.target.files?.[0] && handleImageUpload(e.target.files[0])}
                />
              </label>
            </div>

            {locatingMsg && (
              <div className="rounded-lg border border-sky-200 bg-sky-50 p-2.5 text-[11px] text-sky-900">
                {locatingMsg}
              </div>
            )}

            {photoPreview && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 space-y-2">
                <img src={photoPreview} alt="Uploaded land" className="mx-auto max-h-40 rounded-lg object-contain" />
                {exifInfo?.camera_model && (
                  <div className="text-[10px] text-slate-500">Camera: {exifInfo.camera_model} {exifInfo.timestamp ? `· ${exifInfo.timestamp}` : ''}</div>
                )}
                {exifInfo?.visual_analysis && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-[11px] text-emerald-950 space-y-1">
                    <div className="flex items-center justify-between font-bold">
                      <span>Gemini Vision Photo Inspection</span>
                      <StatusBadge severity="green">{exifInfo.visual_analysis.land_category}</StatusBadge>
                    </div>
                    <p>{exifInfo.visual_analysis.summary}</p>
                    {exifInfo.visual_analysis.visible_text && (
                      <p><strong>Visible text/signboards:</strong> {exifInfo.visual_analysis.visible_text}</p>
                    )}
                    {exifInfo.visual_analysis.location_clues?.length > 0 && (
                      <ul className="list-disc pl-4">
                        {exifInfo.visual_analysis.location_clues.map((c: string) => <li key={c}>{c}</li>)}
                      </ul>
                    )}
                    {exifInfo.visual_analysis.verification_next_step && (
                      <p className="text-[10px] text-emerald-900"><strong>Next step:</strong> {exifInfo.visual_analysis.verification_next_step}</p>
                    )}
                  </div>
                )}
              </div>
            )}

            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Quick-Jump Karnataka Districts</div>
              <div className="flex flex-wrap gap-1">
                {DISTRICT_PRESETS.map((d) => (
                  <button
                    key={d.name}
                    type="button"
                    onClick={() => {
                      setLat(String(d.lat));
                      setLon(String(d.lon));
                      setMethod('map_pin');
                      runIdentify(d.lat, d.lon, 'map_pin', null);
                    }}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[10px] font-medium text-slate-700 hover:bg-navy-50 hover:text-navy-900"
                  >
                    <Navigation className="mr-0.5 inline h-2.5 w-2.5" />{d.name}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block font-medium text-slate-600">Latitude</label>
                <input value={lat} onChange={(e) => { setLat(e.target.value); setMethod('lat_lng'); }} className="w-full rounded-lg border border-slate-300 px-2.5 py-2" />
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-600">Longitude</label>
                <input value={lon} onChange={(e) => { setLon(e.target.value); setMethod('lat_lng'); }} className="w-full rounded-lg border border-slate-300 px-2.5 py-2" />
              </div>
            </div>
            {accuracy !== null && <div className="text-[11px] text-slate-500">Reported GPS accuracy: ±{accuracy} meters</div>}
            <label className="flex items-center gap-2 text-[11px] text-slate-600">
              <input type="checkbox" checked={consentSave} onChange={(e) => setConsentSave(e.target.checked)} />
              Save visit report to my account (consent)
            </label>
            <button
              type="button"
              disabled={identifying}
              onClick={() => runIdentify(parseFloat(lat), parseFloat(lon), method, accuracy)}
              className="w-full rounded-xl bg-emerald-700 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
            >
              {identifying ? 'Checking Coordinates & Locality...' : 'Inspect Coordinates & Locality'}
            </button>
          </div>

          {result && (
            <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 text-xs shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-slate-900">Lookup Result</span>
                <StatusBadge severity="amber">{result.match_status}</StatusBadge>
              </div>
              <div><strong>Coordinates:</strong> {result.latitude}, {result.longitude}</div>
              <div><strong>In Karnataka Bounding Box:</strong> {result.matched_parcel?.in_karnataka_region ? 'Yes' : 'No'}</div>
              {result.matched_parcel?.nearest_reference_district && (
                <div><strong>Nearest Reference District:</strong> {result.matched_parcel.nearest_reference_district} (~{result.matched_parcel.approx_distance_to_district_center_km} km from HQ)</div>
              )}
              {result.matched_parcel?.locality_reference?.display_name && (
                <div className="rounded-lg border border-sky-200 bg-sky-50 p-2.5 text-[11px] text-sky-950">
                  <strong>OpenStreetMap Locality Reference:</strong> {result.matched_parcel.locality_reference.display_name}
                  <div className="mt-0.5 text-[10px] text-sky-800">{result.matched_parcel.locality_reference.source}</div>
                </div>
              )}
              <div className="rounded-lg bg-slate-50 p-2 text-[11px]">
                <strong>Survey / Owner:</strong> Not guessed (authorized Dishaank/Bhoomi API required).
              </div>
              <a
                href={`https://www.openstreetmap.org/?mlat=${result.latitude}&mlon=${result.longitude}#map=17/${result.latitude}/${result.longitude}`}
                target="_blank"
                rel="noreferrer"
                className="mr-3 inline-flex items-center gap-1 font-semibold text-navy-700 hover:underline"
              >
                Open in OSM <ExternalLink className="h-3 w-3" />
              </a>
              <a
                href="https://ksrsac.karnataka.gov.in/"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-emerald-700 hover:underline"
              >
                Compare on Dishaank / KSRSAC <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">Saved Visit Points ({observations.length})</h3>
            <div className="max-h-48 space-y-1.5 overflow-y-auto text-[11px]">
              {observations.map((o) => (
                <button
                  key={o.id}
                  type="button"
                  onClick={() => {
                    setLat(String(o.latitude));
                    setLon(String(o.longitude));
                    moveMarker(o.latitude, o.longitude, o.accuracy_meters);
                  }}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-left hover:bg-slate-100"
                >
                  <span className="flex items-center gap-1"><MapPin className="h-3 w-3 text-navy-700" /> {o.latitude}, {o.longitude}</span>
                  <span className="text-slate-400">{o.input_method}</span>
                </button>
              ))}
              {observations.length === 0 && <p className="text-slate-400">No saved visit points yet.</p>}
            </div>
          </div>
        </div>

        <div className="lg:col-span-7">
          <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
            <div className="mb-2 text-xs text-slate-500">Click anywhere on the Karnataka map to drop a pin, or use My GPS / Upload Land Photo.</div>
            <div ref={mapDivRef} className="h-[560px] w-full" />
          </div>
        </div>
      </div>
    </div>
  );
}
