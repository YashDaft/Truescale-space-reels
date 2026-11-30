// Scene "flyby" (line): Earth, the Moon's orbit, and an object's path past
// Earth. The closest distance is drawn to scale against the Moon's orbit,
// using one fact: the closest distance in lunar distances (Earth-Moon distances).
// Earth and the object are dots, not to scale; the footnote says so.
//
// Parameters (see scene_catalog.json):
//   distance_ld_fact: the closest distance, in lunar distances
//   object_label: the object's name
//   footnote: small print, e.g. what is simplified and the source

import React from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {useFacts} from '../facts';
import {LINE_COLORS} from '../styles/line';
import {SceneProps} from '../types';

const {ink: INK, dim: DIM, accent: ACCENT, background: BACKGROUND} = LINE_COLORS;
const EARTH = {x: 540, y: 1000};
const MAX_PX = 400; // the larger of the Moon's orbit and the closest distance gets this radius
const PATH_ANGLE = (-35 * Math.PI) / 180; // the object travels down-left to up-right

export const Flyby: React.FC<SceneProps> = ({params}) => {
	const frame = useCurrentFrame();
	const {durationInFrames} = useVideoConfig();
	const facts = useFacts();
	const distanceLd = facts.value(params.distance_ld_fact as string);

	// Scale: whichever is bigger, the Moon's orbit or the closest distance, fits MAX_PX
	const pxPerLd = MAX_PX / Math.max(distanceLd, 1);
	const moonR = pxPerLd;
	const closest = distanceLd * pxPerLd;

	// The path is a straight line whose nearest point to Earth is `closest` away
	const along = {x: Math.cos(PATH_ANGLE), y: Math.sin(PATH_ANGLE)};
	const normal = {x: -along.y, y: along.x};
	const nearest = {x: EARTH.x + normal.x * closest, y: EARTH.y + normal.y * closest};
	const pathLength = 1400;

	const drawIn = interpolate(frame, [0, 30], [0, 1], {extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});
	// The object moves along the path, passing the nearest point about two thirds of the way
	// through, and stops before it leaves the screen
	const travel = interpolate(frame, [30, durationInFrames - 20], [-pathLength / 2, pathLength / 5], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
		easing: Easing.inOut(Easing.sin),
	});
	const object = {x: nearest.x + along.x * travel, y: nearest.y + along.y * travel};
	const passed = travel >= 0;
	const markShown = interpolate(travel, [-60, 0], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

	// The Moon goes slowly round its orbit
	const moonAngle = -Math.PI / 2 + frame / 140;
	const moon = {x: EARTH.x + Math.cos(moonAngle) * moonR, y: EARTH.y + Math.sin(moonAngle) * moonR};
	const trailStart = {x: nearest.x - along.x * pathLength / 2, y: nearest.y - along.y * pathLength / 2};

	return (
		<AbsoluteFill style={{background: BACKGROUND}}>
			<svg width={1080} height={1920}>
				{/* The Moon's orbit and the Moon */}
				<circle cx={EARTH.x} cy={EARTH.y} r={moonR} fill="none" stroke={INK} strokeOpacity={0.3 * drawIn} strokeWidth={1.5} strokeDasharray="6 8" />
				<circle cx={moon.x} cy={moon.y} r={7} fill={INK} opacity={0.8 * drawIn} />
				<text x={moon.x + 16} y={moon.y + 8} fill={DIM} fontFamily="Inter" fontWeight={300} fontSize={28} opacity={drawIn}>
					Moon
				</text>

				{/* Earth */}
				<circle cx={EARTH.x} cy={EARTH.y} r={13} fill={INK} opacity={drawIn} />
				<text x={EARTH.x - 22} y={EARTH.y + 8} textAnchor="end" fill={INK} fontFamily="Inter" fontWeight={500} fontSize={30} opacity={drawIn}>
					Earth
				</text>

				{/* The path ahead (faint) and behind (bright) */}
				<line
					x1={trailStart.x}
					y1={trailStart.y}
					x2={nearest.x + along.x * pathLength / 2}
					y2={nearest.y + along.y * pathLength / 2}
					stroke={INK}
					strokeOpacity={0.12 * drawIn}
					strokeWidth={1.5}
				/>
				<line x1={trailStart.x} y1={trailStart.y} x2={object.x} y2={object.y} stroke={ACCENT} strokeOpacity={0.85} strokeWidth={3} strokeLinecap="round" />

				{/* The closest distance, marked when the object gets there */}
				<g opacity={markShown}>
					<line x1={EARTH.x} y1={EARTH.y} x2={nearest.x} y2={nearest.y} stroke={ACCENT} strokeWidth={2} strokeDasharray="4 6" />
					<circle cx={nearest.x} cy={nearest.y} r={5} fill="none" stroke={ACCENT} strokeWidth={2} />
				</g>

				{/* The object */}
				<circle cx={object.x} cy={object.y} r={passed ? 9 : 10} fill={ACCENT} />
				{/* The name goes on the left of the dot near the right edge, so it never runs off screen */}
				<text
					x={object.x > 700 ? object.x - 20 : object.x + 20}
					y={object.y - 16}
					textAnchor={object.x > 700 ? 'end' : 'start'}
					fill={ACCENT}
					fontFamily="Inter"
					fontWeight={500}
					fontSize={32}
				>
					{facts.text(params.object_label as string)}
				</text>
			</svg>

			<div style={{position: 'absolute', left: 80, right: 80, top: 1620, fontFamily: 'Inter', fontWeight: 300, fontSize: 26, color: DIM, lineHeight: 1.5}}>
				{facts.text(params.footnote as string)}
			</div>
		</AbsoluteFill>
	);
};
