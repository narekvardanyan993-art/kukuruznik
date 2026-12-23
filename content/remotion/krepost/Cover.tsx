import React, { useEffect, useState } from 'react';
import { AbsoluteFill, Img, continueRender, delayRender, staticFile } from 'remotion';
import { loadFonts } from '../karta/hook/common';
import { C, CX, Finish, Frame, GOLD, Lamp } from './parts';
import { DarkHall } from './S3';
export const Cover: React.FC = () => {
  const [h] = useState(() => delayRender('fonts')); useEffect(() => { loadFonts().then(() => continueRender(h)); }, [h]);
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <DarkHall />
      <AbsoluteFill style={{ mixBlendMode: 'screen', background: 'radial-gradient(60% 40% at 46% 44%, rgba(255,196,110,.42), rgba(255,170,80,0))' }} />
      <Frame x={160} y={472} w={680} h={542} b={24}><Img src={staticFile('hall.jpg')} style={{ width: 680, height: 542 }} /></Frame>
      <div style={{ position: 'absolute', left: CX, top: 398, transform: 'translate(-50%, -50%) rotate(-4deg)', background: C.cream, borderRadius: 14, padding: '18px 24px', boxShadow: '0 20px 40px rgba(0,0,0,.55)' }}>
        <div style={{ border: `9px solid ${C.accent}`, borderRadius: 12, padding: '10px 28px 20px', fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 98, lineHeight: 1, color: C.accent, whiteSpace: 'nowrap' }}>ԱՐԳԵԼԵՑԻՆ</div>
      </div>
      <Lamp x={196} y={1196} scale={0.5} flame={1} dim={0.7} />
      <div style={{ position: 'absolute', left: 290, top: 1052, whiteSpace: 'nowrap', filter: 'drop-shadow(0 10px 16px rgba(0,0,0,.7))' }}>
        <div style={{ fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 106, lineHeight: 1.16, background: GOLD, WebkitBackgroundClip: 'text', color: 'transparent' }}>ԽԱՂԱՑԻՆ</div>
        <div style={{ fontFamily: 'KArmBlack, KSerif', fontWeight: 900, fontSize: 46, lineHeight: 1, color: C.cream, marginTop: 2 }}>Երևան, 1827</div>
      </div>
      <Finish dark />
    </AbsoluteFill>);
};
