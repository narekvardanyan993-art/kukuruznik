// Монтажёр, шаг 2: композиция «studio» — читает board.json (props.board) и рисует сцены грамматики покадрово.
// Картинки — staticFile(путь от корня репозитория), как в Items.tsx; шрифты — useKitFonts (kit/core).
import React from 'react';
import { staticFile, useCurrentFrame, AbsoluteFill } from 'remotion';
import { useKitFonts } from '../kit/core';
import { BoardFrame, Board, boardFrames } from './scenes';

export const StudioBoard: React.FC<{ board: Board }> = ({ board }) => {
  const frame = useCurrentFrame();
  const ok = useKitFonts();
  if (!ok) return null;
  return (
    <AbsoluteFill>
      <BoardFrame b={board} frame={frame} img={(src) => staticFile(src.replace(/^repo:/, ''))} />
    </AbsoluteFill>
  );
};
export const studioMeta = ({ props }: any) => ({ durationInFrames: Math.max(1, boardFrames(props.board)), fps: props.board.fps, width: 1080, height: 1920 });
