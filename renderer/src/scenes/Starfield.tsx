// Scenes "big_number" and "starfield" (cinematic): a slowly drifting field of
// stars over a soft coloured glow. "starfield" is a backdrop for lines of text
// (a hook or an ending). "big_number" also reveals one fact-sheet number,
// large, in the middle of the screen. Not to scale: this style is about mood.
//
// Parameters (see scene_catalog.json):
//   tint: the colour of the glow
//   big_number only: number_fact (shown from the fact sheet's display), label (optional small line under it)

import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, useCurrentFrame, useVideoConfig} from 'remotion';
import {useFacts} from '../facts';
import {SceneProps} from '../types';

const TINTS: Record<string, [string, string]> = {
	warm: ['rgba(255,150,80,0.35)', 'rgba(120,40,20,0.25)'],
	cool: ['rgba(80,150,255,0.35)', 'rgba(20,40,120,0.25)'],
	violet: ['rgba(190,110,255,0.35)', 'rgba(70,20,120,0.25)'],
};
const STARS = 260;

const Backdrop: React.FC<{tint: string}> = ({tint}) => {
	const frame = useCurrentFrame();
	const [inner, outer] = TINTS[tint] ?? TINTS.cool;
	// Stars drift towards the viewer: each one moves out from the centre and brightens
	const stars = new Array(STARS).fill(0).map((_, i) => {
		const angle = random(`a${i}`) * Math.PI * 2;
		const depth = (random(`d${i}`) + frame / 900) % 1; // 0 = far, 1 = near
		const distance = 60 + depth * depth * 1300;
		return {
			x: 540 + Math.cos(angle) * distance,
			y: 960 + Math.sin(angle) * distance,
			r: 0.6 + depth * 2.6,
			opacity: Math.min(1, depth * 1.6) * (0.5 + 0.5 * random(`b${i}`)),
		};
	});

	return (
		<AbsoluteFill style={{background: '#020308'}}>
			<AbsoluteFill
				style={{
					background: `radial-gradient(ellipse at ${50 + Math.sin(frame / 120) * 6}% ${45 + Math.cos(frame / 150) * 4}%, ${inner}, ${outer} 45%, transparent 75%)`,
				}}
			/>
			<svg width={1080} height={1920}>
				{stars.map((s, i) => (
					<circle key={i} cx={s.x} cy={s.y} r={s.r} fill="#fff" opacity={s.opacity} />
				))}
			</svg>
		</AbsoluteFill>
	);
};

export const StarfieldScene: React.FC<SceneProps> = ({params}) => <Backdrop tint={(params.tint as string) ?? 'cool'} />;

export const BigNumber: React.FC<SceneProps> = ({params}) => {
	const frame = useCurrentFrame();
	const {durationInFrames} = useVideoConfig();
	const facts = useFacts();
	const numberFact = params.number_fact as string;
	const label = params.label as string | undefined;

	const appear = interpolate(frame, [12, 45], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.quad)});
	const leave = interpolate(frame, [durationInFrames - 15, durationInFrames], [1, 0], {extrapolateLeft: 'clamp'});
	const push = interpolate(frame, [0, durationInFrames], [1, 1.08]);

	return (
		<AbsoluteFill>
			<Backdrop tint={(params.tint as string) ?? 'warm'} />
			<div
				style={{
					position: 'absolute',
					left: 60,
					right: 60,
					top: 620,
					textAlign: 'center',
					color: '#ffd28f',
					opacity: appear * leave,
					filter: `blur(${(1 - appear) * 16}px)`,
					transform: `scale(${push})`,
					textShadow: '0 4px 60px rgba(255,180,90,0.55)',
				}}
			>
				<div style={{fontFamily: 'Cormorant Garamond', fontWeight: 500, fontSize: 190, lineHeight: 1}}>{facts.display[numberFact]}</div>
				{label ? (
					<div style={{fontFamily: 'Cormorant Garamond', fontWeight: 500, fontSize: 56, color: '#f4ede2', marginTop: 24, opacity: 0.85}}>
						{facts.text(label)}
					</div>
				) : null}
			</div>
		</AbsoluteFill>
	);
};
