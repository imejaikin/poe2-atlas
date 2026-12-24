import React from 'react'
import {Icons} from './icons'
const each = (n: number) => Array.from({ length: n }, (_, i) => i)
export function Compass() {
  return (
    <svg viewBox="-34 -34 68 68" width="50" height="50" fill="none" stroke="currentColor" aria-hidden="true">
      <circle r="24" />
      <circle r="20" opacity=".6" />
      {each(32).map((i) => (
        <path key={i} transform={'rotate(' + i * 11.25 + ')'} d="M0 -21v-3" />
      ))}
      {each(8).map((i) => (
        <g key={i} transform={'rotate(' + i * 45 + ') scale(' + (i % 2 ? 0.54 : 1) + ')'}>
          <path d="M-5 -6 0 -33 5 -6 0 0Z" fill="#141819" />
          <path d="M0 -32V0L-5 -6Z" fill="currentColor" />
        </g>
      ))}
      <circle r="5" fill="#121619" />
      <circle r="2" fill="currentColor" />
    </svg>
  )
}

function landscape(layer: number) {
  const peaks = [
    [120, 52, 105, 73, 125, 108, 140, 132, 110, 126, 60, 98, 51, 100],
    [111, 135, 86, 125, 116, 158, 135, 144, 148, 106, 122, 91, 123, 100],
    [98, 150, 147, 172, 165, 201, 187, 172, 180, 158, 166, 135, 152, 91],
    [140, 163, 195, 205, 202, 223, 236, 227, 200, 189, 191, 169, 149, 141],
  ]
  const points = each(651).map((i) => {
    const k = Math.min(12, Math.floor(i / 50)),
      f = i / 50 - k
    const p = peaks[layer],
      x = i * 2
    const y =
      p[k] * (1 - f) +
      p[k + 1] * f +
      4 * Math.sin(i * 0.27 + layer) +
      2 * Math.cos(i * 0.8) +
      2 * Math.sin(i * 12.23) +
      Math.sin(i * 1.7)
    return [x, y]
  })
  return (
    <g key={layer}>
      <path
        d={'M0 300 L' + points.join(' ') + 'L1300 300Z'}
        fill={['#26393f', '#203038', '#19282f', '#111c22'][layer]}
        stroke="#98b9c9"
        strokeOpacity=".24"
      />
      {points.map(([x, y], i) => (
        <path
          key={i}
          d={`M${x} ${y}l${((i % 9) + 7) * Math.sin(i * 0.13 + layer)} ${9 + ((i * 17) % 28)}`}
          stroke="#b3cdd5"
          opacity={0.04 + 0.07 * Math.sin(i * 0.2) ** 2}
        />
      ))}
    </g>
  )
}
export const panorama = (
  <svg className="panorama" viewBox="0 0 1300 300" preserveAspectRatio="none" aria-hidden="true">
    <defs>
      <radialGradient id="sky" cx="50%" cy="80%" r="74%">
        <stop stopColor="#55727a" />
        <stop offset="1" stopColor="#101a22" />
      </radialGradient>
      <linearGradient id="fog" x2="0" y2="1">
        <stop stopColor="#0d1318" stopOpacity=".15" />
        <stop offset=".55" stopColor="#0e161c" stopOpacity=".32" />
        <stop offset="1" stopColor="#0e1316" />
      </linearGradient>
      <filter id="grain">
        <feTurbulence type="fractalNoise" baseFrequency=".67" numOctaves="3" />
      </filter>
    </defs>
    <rect width="1300" height="300" fill="url(#sky)" />
    {each(140).map((i) => (
      <circle
        key={i}
        cx={(i * 137.67) % 1300}
        cy={(i * i * 3.59) % 174}
        r={i % 8 === 0 ? 1.1 : 0.6}
        fill="#f3deb1"
        opacity={0.4 + (i % 5) * 0.11}
      />
    ))}
    {each(4).map(landscape)}
    <rect width="1300" height="300" fill="url(#fog)" />
    <rect width="1300" height="300" filter="url(#grain)" opacity=".11" />
  </svg>
)

function Mark({ name }: { name: string }) {
  if (name === "Winter's Bite" || name === 'Impale')
    return (
      <g transform="rotate(36)">
        <path d="M0 -43L9 -7 5 10 0 17 -7 10 -9 -7Z" fill="#4a8ba9" />
        <path d="M0 -43L-1 13 -7 6 -5 -12Z" fill="#cfeffd" />
        <path d="M0 -43L9 -7 1 4Z" fill="#9ad6f0" />
        <path
          d="M-15 17L-20 6 -10 10 0 6 10 10 20 6 15 17 10 13 3 16 3 32 6 36 0 42 -6 36 -3 32 -3 16 -10 13Z"
          stroke="#f8d7a2"
          fill="#8c6437"
        />
        <path d="M-4 18l8 3 -8 3 8 3 -8 3" fill="none" stroke="#ffe0a6" />
        <path d="M0 6l5 6 -5 5 -5-5Z" fill="#8edfff" />
      </g>
    )
  if (name === 'Freeze')
    return (
      <g>
        {[-44, -23, 0, 26, 48].map((r, i) => (
          <g key={r} transform={`translate(${(i - 2) * 5} 22) rotate(${r}) scale(${1 - Math.abs(r) / 110})`}>
            <path d="M0 -61L13 -28 6 2 0 9 -10 -3 -12 -32Z" fill="#5285aa" stroke="#aaddff" />
            <path d="M0 -61L4 -25 -12 -32Z" fill="#c8f4ff" />
            <path d="M0 -61L13 -28 4 -25Z" fill="#84c5ec" />
            <path d="M-12 -32L4 -25 0 9Z" fill="#92dfff" />
            <path d="M4 -25L6 2 13 -28Z" fill="#316083" />
          </g>
        ))}
      </g>
    )
  if (name === 'Shatter')
    return (
      <g>
        {each(12).map((i) => (
          <g key={i} transform={`rotate(${i * 30 + 6}) scale(${1 - (i % 3) * 0.17})`}>
            <path d="M-2 -6L-7 -26 2 -43 4 -24Z" fill={i % 2 ? '#c3effe' : '#64accf'} />
            <path d="M-2 -6L2 -43 4 -24Z" fill="#3c728f" />
            <path d="M-9 -20l-5 -11 1 8Z" fill="#a6e4ff" />
          </g>
        ))}
        <path d="M0 -18L3 -3 18 0 3 3 0 18 -3 3 -18 0 -3 -3Z" fill="white" />
      </g>
    )
  if (/Polcirkeln|Brotherhood/.test(name))
    return (
      <g transform="rotate(25)">
        <ellipse rx="23" ry="29" cy="5" fill="none" stroke="#b88845" strokeWidth="8" />
        <ellipse rx="24" ry="30" cy="5" fill="none" stroke="#ffdb9c" strokeWidth="2" />
        <path d="M0 -40L15 -23 0 -9 -15 -23Z" fill="#3589be" stroke="#ffdb9c" strokeWidth="3" />
        <path d="M0 -40L0 -22 -12 -24Z" fill="#fff" />
      </g>
    )
  return (
    <g>
      {each(6).map((i) => (
        <g key={i} transform={`rotate(${i * 60})`}>
          <path d="M0 -41 L4 -21 0 -7 -4 -21Z" fill="#b9e8fc" />
          <path d="M-10 -28L0 -18 10 -28M-12 -15L0 -9 12 -15" fill="none" stroke="#71b5dc" strokeWidth="3" />
        </g>
      ))}
      <path d="M0 -18L12 0 0 18 -12 0Z" fill="#3a7696" stroke="#e4faff" strokeWidth="2" />
      <path d="M0 -15V12L-9 0Z" fill="#caf3ff" />
    </g>
  )
}

export function Seal({ name }: { name: string }) {
  const icon=React.useContext(Icons)[name]
  return (
    <svg className="seal" viewBox="-62 -62 124 124" aria-hidden="true">
      <circle r="51" fill="#0b131b" stroke="#070a0d" strokeWidth="7" />
      <circle r="51" stroke="currentColor" fill="none" strokeWidth="2" />
      <circle r="46" stroke="currentColor" fill="#17303d" strokeOpacity=".72" />
      <circle r="43" fill="#0d1d2b" />
      {each(48).map((i) => (
        <path
          key={i}
          d="M0 -48V-51"
          transform={'rotate(' + i * 7.5 + ')'}
          stroke="currentColor"
          opacity=".68"
        />
      ))}
      {each(4).map((i) => (
        <path
          key={i}
          d="M0 -61L6 -52 0 -46 -6 -52Z"
          fill="#202830"
          stroke="currentColor"
          strokeWidth="1.7"
          transform={'rotate(' + i * 90 + ')'}
        />
      ))}
      <g className="glyph">
        {icon ? <image href={icon} width="72" height="72" x="-36" y="-36"/> : <Mark name={name}/>}
      </g>
    </svg>
  )
}
