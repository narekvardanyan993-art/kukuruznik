// СОБРАНО icons/build_icons.mjs из icons/dict.json — руками не править.
import place from './lottie/place.json';
import year from './lottie/year.json';
import family from './lottie/family.json';
import house from './lottie/house.json';
import build from './lottie/build.json';
import question from './lottie/question.json';
import time from './lottie/time.json';
import photo from './lottie/photo.json';
import arch from './lottie/arch.json';
import arrow from './lottie/arrow.json';
import shock from './lottie/shock.json';
export const LOTTIE_META = {
 "place": {
  "src": "useAnimations (MIT) «mapPin», hover-replay",
  "w": 32,
  "h": 32,
  "op": 40,
  "fr": 30
 },
 "year": {
  "src": "useAnimations (MIT) «calendar», hover",
  "w": 32,
  "h": 32,
  "op": 8,
  "fr": 30
 },
 "family": {
  "src": "useAnimations (MIT) «users», hover-replay",
  "w": 32,
  "h": 32,
  "op": 38,
  "fr": 30
 },
 "house": {
  "src": "useAnimations (MIT) «home», hover",
  "w": 32,
  "h": 32,
  "op": 31,
  "fr": 60
 },
 "build": {
  "src": "своя Lottie из пути Tabler (MIT) «crane»",
  "w": 32,
  "h": 32,
  "op": 60,
  "fr": 30
 },
 "question": {
  "src": "useAnimations (MIT) «help», loop",
  "w": 32,
  "h": 32,
  "op": 45,
  "fr": 30
 },
 "time": {
  "src": "useAnimations (MIT) «clock», hover-replay",
  "w": 32,
  "h": 32,
  "op": 40,
  "fr": 30
 },
 "photo": {
  "src": "useAnimations (MIT) «image», hover-replay",
  "w": 32,
  "h": 32,
  "op": 36,
  "fr": 30
 },
 "arch": {
  "src": "своя Lottie из пути Tabler (MIT) «building-arch»",
  "w": 32,
  "h": 32,
  "op": 60,
  "fr": 30
 },
 "arrow": {
  "src": "useAnimations (MIT) «arrowRight», hover-replay",
  "w": 32,
  "h": 32,
  "op": 36,
  "fr": 30
 },
 "shock": {
  "src": "useAnimations (MIT) «alertTriangle», loop",
  "w": 32,
  "h": 32,
  "op": 30,
  "fr": 30
 }
};
export const LOTTIE: Record<string, any> = { place, year, family, house, build, question, time, photo, arch, arrow, shock };
