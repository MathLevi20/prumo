import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  effect,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import * as L from 'leaflet';

import { Theme } from '../core/theme.service';

export interface PontoMapa {
  id: number;
  nome: string;
  lat: number;
  lng: number;
  tom: 'ok' | 'warn' | 'risk' | 'brand';
  sub?: string;
}

const CORES: Record<PontoMapa['tom'], string> = { ok: '#047857', warn: '#c8892b', risk: '#b91c1c', brand: '#136f5f' };
const TERESINA: L.LatLngTuple = [-5.0892, -42.8016];

function pino(tom: PontoMapa['tom'], ativo = false): L.DivIcon {
  const cor = CORES[tom];
  const tam = ativo ? 40 : 34;
  return L.divIcon({
    className: 'marcador-prumo',
    iconSize: [tam, tam],
    iconAnchor: [tam / 2, tam],
    popupAnchor: [0, -tam],
    html: `<span class="map-pin map-pin--${tom}${ativo ? ' is-active' : ''}">
      <svg width="${tam}" height="${tam}" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 22.5s7.2-6.6 7.2-11.8a7.2 7.2 0 1 0-14.4 0C4.8 15.9 12 22.5 12 22.5Z"
              fill="${cor}" stroke="#fff" stroke-width="1.8"/>
        <circle cx="12" cy="10.4" r="2.7" fill="#fff"/>
      </svg>
    </span>`,
  });
}

/** Mapa georreferenciado da carteira (critério 6 do edital). Também funciona como seletor de localização. */
@Component({
  selector: 'p-mapa',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<div #alvo class="size-full min-h-[inherit] overflow-hidden rounded-[inherit] bg-surface-3"></div>`,
  host: { class: 'block isolate' },
})
export class Mapa {
  readonly pontos = input<PontoMapa[]>([]);
  /** Modo seletor: clique posiciona o marcador e emite as coordenadas. */
  readonly selecionavel = input(false);
  readonly posicao = input<{ lat: number; lng: number } | null>(null);
  /** Polígono georreferenciado do terreno [[lat, lng], ...] (critério 6 do edital). */
  readonly poligono = input<[number, number][]>([]);
  readonly desenhavel = input(false);
  readonly escolher = output<number>();
  readonly mover = output<{ lat: number; lng: number }>();
  readonly poligonoChange = output<[number, number][]>();

  private readonly tema = inject(Theme);
  private readonly alvo = viewChild.required<ElementRef<HTMLElement>>('alvo');
  private mapa?: L.Map;
  private tiles?: L.TileLayer;
  private camada = L.layerGroup();
  private marcadorSelecao?: L.Marker;

  constructor() {
    afterNextRender(() => {
      this.mapa = L.map(this.alvo().nativeElement, {
        zoomControl: false,
        attributionControl: false,
        scrollWheelZoom: false,
      }).setView(TERESINA, 12);

      this.tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap',
      }).addTo(this.mapa);
      this.aplicarTomTiles();

      L.control.attribution({ position: 'bottomleft', prefix: false }).addTo(this.mapa);
      L.control.zoom({ position: 'bottomright' }).addTo(this.mapa);
      this.controleReenquadrar();

      this.camada.addTo(this.mapa);
      this.mapa.on('click', (ev: L.LeafletMouseEvent) => {
        if (this.desenhavel()) {
          const atual = this.poligono() ?? [];
          const novo: [number, number][] = [...atual, [+ev.latlng.lat.toFixed(6), +ev.latlng.lng.toFixed(6)]];
          this.poligonoChange.emit(novo);
          return;
        }
        if (!this.selecionavel()) return;
        this.posicionar(ev.latlng.lat, ev.latlng.lng);
        this.mover.emit({ lat: +ev.latlng.lat.toFixed(6), lng: +ev.latlng.lng.toFixed(6) });
      });
      this.desenhar();
      setTimeout(() => this.mapa?.invalidateSize(), 50);
    });

    effect(() => {
      this.pontos();
      this.posicao();
      this.poligono();
      this.desenhar();
    });

    effect(() => {
      this.tema.tema();
      this.aplicarTomTiles();
    });

    inject(DestroyRef).onDestroy(() => this.mapa?.remove());
  }

  private aplicarTomTiles(): void {
    const escuro = this.tema.tema() === 'dark';
    this.tiles?.getContainer()?.classList.toggle('tiles-escuros', escuro);
  }

  private controleReenquadrar(): void {
    if (!this.mapa) return;
    const mapa = this.mapa;
    const Controle = L.Control.extend({
      options: { position: 'bottomright' as L.ControlPosition },
      onAdd: () => {
        const btn = L.DomUtil.create('button', 'map-reset');
        btn.type = 'button';
        btn.title = 'Reenquadrar os pontos';
        btn.setAttribute('aria-label', 'Reenquadrar os pontos');
        btn.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 8V5a2 2 0 0 1 2-2h3M16 3h3a2 2 0 0 1 2 2v3M21 16v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3"/>
          <circle cx="12" cy="12" r="2.5"/></svg>`;
        L.DomEvent.disableClickPropagation(btn);
        L.DomEvent.on(btn, 'click', () => this.enquadrar());
        return btn;
      },
    });
    new Controle().addTo(mapa);
  }

  private enquadrar(): void {
    const pts = this.pontos();
    if (!this.mapa) return;
    if (pts.length === 1) this.mapa.setView([pts[0].lat, pts[0].lng], 14, { animate: true });
    else if (pts.length > 1) {
      this.mapa.fitBounds(L.latLngBounds(pts.map(p => [p.lat, p.lng] as L.LatLngTuple)), {
        padding: [56, 56],
        maxZoom: 14,
        animate: true,
      });
    } else this.mapa.setView(TERESINA, 12, { animate: true });
  }

  private posicionar(lat: number, lng: number): void {
    if (!this.mapa) return;
    if (!this.marcadorSelecao) this.marcadorSelecao = L.marker([lat, lng], { icon: pino('brand', true) }).addTo(this.mapa);
    else this.marcadorSelecao.setLatLng([lat, lng]);
  }

  private desenhar(): void {
    if (!this.mapa) return;
    this.camada.clearLayers();
    const pos = this.posicao();
    const poli = this.poligono() ?? [];

    if (poli.length > 0) {
      const latlngs = poli.map(v => [v[0], v[1]] as L.LatLngTuple);
      if (latlngs.length >= 3) {
        L.polygon(latlngs, {
          color: '#0f766e',
          fillColor: '#14b8a6',
          fillOpacity: 0.28,
          weight: 2.5,
        }).addTo(this.camada);
      } else if (latlngs.length === 2) {
        L.polyline(latlngs, { color: '#0f766e', weight: 2.5, dashArray: '4 4' }).addTo(this.camada);
      }
      for (const v of latlngs) {
        L.circleMarker(v, { radius: 5, color: '#fff', weight: 2, fillColor: '#0f766e', fillOpacity: 1 }).addTo(this.camada);
      }
      if (!this.desenhavel() && latlngs.length >= 3) {
        this.mapa.fitBounds(L.latLngBounds(latlngs), { padding: [36, 36], maxZoom: 18 });
        return;
      }
    }

    if (this.selecionavel()) {
      if (pos) {
        this.posicionar(pos.lat, pos.lng);
        this.mapa.setView([pos.lat, pos.lng], 15);
      }
      return;
    }
    const pts = this.pontos();
    for (const p of pts) {
      const m = L.marker([p.lat, p.lng], { icon: pino(p.tom), title: p.nome, keyboard: true });
      const div = document.createElement('div');
      const titulo = document.createElement('strong');
      titulo.textContent = p.nome;
      div.appendChild(titulo);
      if (p.sub) {
        const sub = document.createElement('div');
        sub.textContent = p.sub;
        sub.className = 'prumo-tip__sub';
        div.appendChild(sub);
      }
      m.bindTooltip(div, { direction: 'top', offset: [0, -34], className: 'prumo-tip', opacity: 1 });
      m.on('click', () => this.escolher.emit(p.id));
      m.addTo(this.camada);
    }
    if (pts.length === 1) this.mapa.setView([pts[0].lat, pts[0].lng], 14);
    else if (pts.length > 1) {
      this.mapa.fitBounds(L.latLngBounds(pts.map(p => [p.lat, p.lng] as L.LatLngTuple)), {
        padding: [56, 56],
        maxZoom: 14,
      });
    }
  }
}
