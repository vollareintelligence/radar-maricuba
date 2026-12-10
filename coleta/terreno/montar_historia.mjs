// Monta site/terreno/places/marica-rj/story.json a partir das obras paralisadas (dados/consolidado/obras_mapa.json).
// Uso: node coleta/terreno/montar_historia.mjs
import fs from 'node:fs';
import { buildFlightPlan } from '../../site/terreno/flight.js';

const meta = JSON.parse(fs.readFileSync('site/terreno/places/marica-rj/assets/meta.json', 'utf8'));
const { obras } = JSON.parse(fs.readFileSync('dados/consolidado/obras_mapa.json', 'utf8'));
const H = meta.halfKm, LIM = H * 0.88, cosL = Math.cos(meta.lat * Math.PI / 180);
const km = o => ({ xKm: +((o.lng - meta.lon) * 111.32 * cosL).toFixed(2), zKm: +(-(o.lat - meta.lat) * 110.57).toFixed(2) });
const curto = (t, n = 46) => { t = (t || '').replace(/\s+/g, ' ').trim(); if (t.length <= n) return t; const c = t.slice(0, n); return c.slice(0, c.lastIndexOf(' ')) + '…'; };
const cap = t => t ? t[0].toUpperCase() + t.slice(1).toLowerCase() : t;

const par = obras.filter(o => o.sit === 'paralisada' && o.lat && o.lng)
  .map(o => ({ o, ...km(o) })).filter(p => Math.abs(p.xKm) <= LIM && Math.abs(p.zKm) <= LIM)
  .sort((a, b) => a.xKm - b.xKm);   // de oeste para leste

const explorePlaces = par.map(p => ({
  year: 'Paralisada:', name: curto(p.o.obj, 40), caption: `${curto(cap(p.o.obj))} — ${p.o.bairro || 'bairro não informado'}`,
  xKm: p.xKm, zKm: p.zKm, era: '2026', azim: 0,
}));
// passeio guiado: 8 obras espalhadas de oeste a leste
const passo = Math.max(1, Math.floor(par.length / 8));
const tour = explorePlaces.filter((_, i) => i % passo === 0).slice(0, 8)
  .map(e => ({ year: e.year, caption: e.caption, xKm: e.xKm, zKm: e.zKm, isAreaWide: false, highlightWords: [], accentKind: 0 }));

const story = {
  title: 'Maricá, RJ', lat: meta.lat, lon: meta.lon, halfKm: H, duration: 80,
  showPlaceSign: false, captionStyle: 'holo3d', captionHardCutOut: false, todayLabel: false, fadeOutSec: 1.8,
  timelineYears: [2016, 2026],
  historicalMaps: [
    { t: 0, file: 'layers/historical/satelite_2016.webp', fadeDur: 0 },
    { t: 60, file: 'layers/historical/osm_modern.webp', fadeDur: 1.9 },
  ],
  yearKeys: [[0, 2016], [60, 2026], [80, 2026]],
  explorePlaces,
};
buildFlightPlan(tour, story, { applyToStory: true });
fs.writeFileSync('site/terreno/places/marica-rj/story.json', JSON.stringify(story, null, 2));
fs.writeFileSync('site/terreno/places.json', JSON.stringify({ defaultId: 'marica-rj', places: [
  { id: 'marica-rj', title: 'Maricá, RJ', halfKm: H, lat: meta.lat, lon: meta.lon, maxElev: 1.0, hasPreview: false }] }, null, 2));
console.log(`paralisadas com coordenada no bloco: ${par.length}; no passeio: ${tour.length}; duração ${story.duration}s`);
