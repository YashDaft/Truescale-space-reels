// Scene "size_compare" (flat): starts close up on the smaller body, then zooms
// out until the larger one is revealed beside it. Both are drawn at their true
// size ratio, worked out from two fact-sheet values in the same unit. If the
// smaller body ends up too small to see, a ring and a line point to it.
//
// Parameters (see scene_catalog.json):
//   small_fact, large_fact: the two sizes (both diameters or both radii, same unit)
//   small_label, large_label: their names
//   small_look, large_look: how each is drawn

import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {useFacts} from '../facts';
import {SceneProps} from '../types';

const BG = '#23306e';
const BG_DEEP = '#18214f';
const TEXT = '#ffffff';
const ACCENT = '#ffd166';
const GROUND_Y = 1330; // both bodies sit on this line, like objects on a shelf
const START_SIZE_PX = 340; // the small body's diameter when the scene starts
const FINAL_WIDTH_PX = 860; // both bodies together fit this width at the end
// Space between the bodies, as a share of the large one's diameter. Wider when the
// small one will be tiny, to leave room for its pointer and name.
const gapShare = (ratio: number) => (ratio > 20 ? 0.32 : 0.12);

type Look = 'rocky' | 'gas' | 'ice' | 'earth' | 'moon' | 'star' | 'asteroid';

const COLORS: Record<Look, {base: string; detail: string}> = {
	rocky: {base: '#c97b4b', detail: '#8f5b3d'},
	gas: {base: '#e4ad72', detail: '#c97b4b'},
	ice: {base: '#7fd1e8', detail: '#4aa3c7'},
	earth: {base: '#3d8bfd', detail: '#5cc57a'},
	moon: {base: '#c9c9cf', detail: '#9a9aa3'},
	star: {base: '#ffd166', detail: '#ff9f43'},
	asteroid: {base: '#9b8a7a', detail: '#6e6157'},
};

// One body, drawn with radius 1 around (0, 0); the caller scales it
const Body: React.FC<{look: Look; id: string; frame: number}> = ({look, id, frame}) => {
	const c = COLORS[look];
	if (look === 'asteroid') {
		// A lumpy outline instead of a circle
		const points = new Array(14).fill(0).map((_, i) => {
			const angle = (i / 14) * Math.PI * 2;
			const r = 0.82 + random(`${id}r${i}`) * 0.18;
			return `${Math.cos(angle) * r},${Math.sin(angle) * r}`;
		});
		return (
			<g>
				<polygon points={points.join(' ')} fill={c.base} />
				<circle cx={-0.3} cy={-0.2} r={0.16} fill={c.detail} />
				<circle cx={0.25} cy={0.3} r={0.11} fill={c.detail} />
				<circle cx={0.35} cy={-0.35} r={0.08} fill={c.detail} />
			</g>
		);
	}
	return (
		<g>
			<clipPath id={`clip-${id}`}>
				<circle r={1} />
			</clipPath>
			<g clipPath={`url(#clip-${id})`}>
				<circle r={1} fill={c.base} />
				{look === 'gas'
					? [-0.7, -0.35, 0.05, 0.45].map((y, i) => <rect key={i} x={-1} y={y} width={2} height={0.16} fill={c.detail} />)
					: null}
				{look === 'earth' ? (
					<>
						<ellipse cx={-0.35} cy={-0.2} rx={0.45} ry={0.32} fill={c.detail} />
						<ellipse cx={0.4} cy={0.35} rx={0.3} ry={0.4} fill={c.detail} />
					</>
				) : null}
				{look === 'rocky' || look === 'moon'
					? [
							[-0.35, -0.3, 0.18],
							[0.3, 0.25, 0.14],
							[0.1, -0.55, 0.09],
							[-0.4, 0.4, 0.1],
						].map(([x, y, r], i) => <circle key={i} cx={x} cy={y} r={r} fill={c.detail} />)
					: null}
				{look === 'ice' ? <ellipse cx={0} cy={0} rx={1} ry={0.25} fill={c.detail} opacity={0.6} /> : null}
				{look === 'star' ? null : <circle cx={0.45} cy={0.15} r={1.02} fill="#000" opacity={0.16} />}
			</g>
			{look === 'star' ? <circle r={1.15 + Math.sin(frame / 6) * 0.03} fill={c.base} opacity={0.25} /> : null}
		</g>
	);
};

export const SizeCompare: React.FC<SceneProps> = ({params}) => {
	const frame = useCurrentFrame();
	const {fps, durationInFrames} = useVideoConfig();
	const facts = useFacts();
	const smallLook = params.small_look as Look;
	const largeLook = params.large_look as Look;

	// True sizes, in "small body diameters"
	const small = facts.value(params.small_fact as string);
	const large = facts.value(params.large_fact as string);
	const ratio = large / small;

	// World layout, in units of the small body's diameter: both sit on the ground (y = 0)
	const largeR = ratio / 2;
	const gap = gapShare(ratio) * ratio + 0.5;
	const largeCenter = {x: 0, y: -largeR};
	const smallCenter = {x: largeR + gap + 0.5, y: -0.5};
	const pairMid = {x: (-largeR + largeR + gap + 1) / 2, y: -Math.max(largeR, 0.5)};

	// Zoom: from the small body filling the view, out to both bodies fitting the width
	const startScale = START_SIZE_PX;
	const endScale = FINAL_WIDTH_PX / (ratio + gap + 1);
	const zoomProgress = interpolate(frame, [36, durationInFrames - 75], [0, 1], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
		easing: Easing.inOut(Easing.cubic),
	});
	// Zoom in log space, so a big ratio still feels like a smooth pull back
	const scale = Math.exp(Math.log(startScale) + (Math.log(endScale) - Math.log(startScale)) * zoomProgress);
	const focus = {
		x: smallCenter.x + (pairMid.x - smallCenter.x) * zoomProgress,
		y: smallCenter.y + (pairMid.y - smallCenter.y) * zoomProgress,
	};
	const screen = (p: {x: number; y: number}) => ({x: 540 + (p.x - focus.x) * scale, y: 960 + (p.y - focus.y) * scale});

	const smallPop = spring({frame: frame - 4, fps, config: {damping: 9, stiffness: 150}});
	const largeShown = interpolate(frame, [36, 60], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
	// Names fade in as the zoom settles, fully visible when it ends
	const labelsShown = interpolate(frame, [durationInFrames - 90, durationInFrames - 75], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

	const s = screen(smallCenter);
	const l = screen(largeCenter);
	const smallPx = 0.5 * scale; // the small body's radius on screen
	const tiny = smallPx < 14;
	const ground = screen({x: 0, y: 0}).y;

	return (
		<AbsoluteFill style={{background: `radial-gradient(circle at 50% 55%, ${BG}, ${BG_DEEP} 75%)`}}>
			<svg width={1080} height={1920}>
				{new Array(40).fill(0).map((_, i) => (
					<circle key={i} cx={random(`sx${i}`) * 1080} cy={random(`sy${i}`) * 1920} r={2 + random(`sr${i}`) * 3} fill="#fff" opacity={0.25 + 0.2 * Math.sin(frame / 10 + i)} />
				))}
				{ground < 1920 ? <line x1={0} y1={ground} x2={1080} y2={ground} stroke="#fff" strokeOpacity={0.12 * largeShown} strokeWidth={3} /> : null}

				<g opacity={largeShown} transform={`translate(${l.x} ${l.y}) scale(${largeR * scale})`}>
					<Body look={largeLook} id="large" frame={frame} />
				</g>
				<g transform={`translate(${s.x} ${s.y}) scale(${Math.max(smallPx, 0.6) * smallPop})`}>
					<Body look={smallLook} id="small" frame={frame} />
				</g>
				{/* When the small body is too small to see, a ring and a line point to it */}
				{tiny ? (
					<g opacity={interpolate(smallPx, [6, 14], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}>
						<circle cx={s.x} cy={s.y} r={26} fill="none" stroke={ACCENT} strokeWidth={4} />
						<line x1={s.x} y1={s.y - 26} x2={s.x} y2={s.y - 150} stroke={ACCENT} strokeWidth={3} />
					</g>
				) : null}
			</svg>

			{/* Names under each body (above the pointer for a tiny one) */}
			<div style={{position: 'absolute', left: 0, right: 0, top: 0, opacity: labelsShown, fontFamily: 'Fredoka', fontWeight: 600, color: TEXT}}>
				<div style={{position: 'absolute', left: l.x - 300, width: 600, top: Math.min(ground + 24, 1700), textAlign: 'center', fontSize: 52}}>
					{facts.text(params.large_label as string)}
				</div>
				<div
					style={{
						position: 'absolute',
						left: Math.min(Math.max(s.x - 170, 20), 720),
						width: 340,
						top: tiny ? s.y - 230 : Math.min(ground + 24, 1700),
						textAlign: 'center',
						fontSize: 44,
						color: ACCENT,
					}}
				>
					{facts.text(params.small_label as string)}
				</div>
			</div>
		</AbsoluteFill>
	);
};
