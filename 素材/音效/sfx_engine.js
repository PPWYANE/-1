// -*- coding: utf-8 -*-
/**
 * 幸存者原型 · 独立 Web Audio 程序化音效引擎（v0.2 独立试听与接入版）
 * ------------------------------------------------------------------
 * 零外部依赖、零音频体积膨胀，可直接通过 <script src="sfx_engine.js"> 加载，
 * 后续也可整段粘贴进 game/index.html 并在对应事件中一行调用：
 *
 *   SFX.unlock()                        // 首次点击/按键时解锁浏览器音频上下文
 *   SFX.playGem(tier)                   // 拾取晶石升调连音 ("small"|"mid"|"large"|"magnet")
 *   SFX.playHit({ crit: false })        // 武器命中 / 暴击命中
 *   SFX.playWaterCannon()               // 御三家① 潮汐水炮
 *   SFX.playFireballLaunch()            // 御三家② 烈焰火球（发射）
 *   SFX.playFireballExplode()           // 御三家② 烈焰火球（爆燃）
 *   SFX.playClawSlash(true)             // 御三家③ 翠影利爪（锐利双段交叉爪痕）
 *   SFX.playHeroHurt()                  // 主角受击（女性小声气声娇喘/柔弱痛呼）
 *   SFX.playFootstep("grass"|"stone")   // 主角奔跑脚步（草地/墓园石板）
 *   SFX.stepRunLoop(dt, moving, surf)   // 挂入 Player.update 按步频自动播脚步声
 *   SFX.playDragonRoar("red"|"blue")    // 稀有龙娘变身真龙咆哮（赤焰红龙/冰翼蓝龙）
 *   SFX.playBossScytheCharge()          // 灾厄 Boss 莉莉丝：红轨举镰预警蓄力
 *   SFX.playBossScytheSlash()           // 灾厄 Boss 莉莉丝：冥镰过顶重斩 + 暗红斩波
 *   SFX.playBossBarrage()               // 灾厄 Boss 莉莉丝：血月弹幕环释放
 */
(function (global) {
  "use strict";

  // 欢快西幻魔晶五声音阶（半音偏移），任意高频连吸都不会产生不协和音
  const GEM_SCALE_SEMITONES = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 26, 28, 31];

  function createSFXEngine() {
    let ctx = null;
    let masterGain = null;
    let compressor = null;
    let whiteBuf = null;
    let warmBuf = null;
    let softClipCurve = null;

    let enabled = true;
    let masterVolume = 0.72;

    // 并发/节流状态（防幸存者大怪潮同帧触发破音）
    const lastTime = Object.create(null);

    // 晶石连吸状态
    let gemStreak = 0;
    let gemLastAt = -999;
    const GEM_STREAK_RESET_SEC = 0.58;

    // 奔跑脚步状态（与主角 8 帧 @ 12.8fps = 0.625s 两步周期对齐 -> 每步 ~0.312s）
    let footParity = 0;
    let footTimer = 0;

    // 女性受击娇喘变体轮换，避免每次完全一模一样
    let hurtVariantIdx = 0;

    // 各声部微调倍率（可在试听台实时调节）
    const mix = {
      gem: 0.90,
      hit: 0.85,
      water: 0.95,
      fire: 0.95,
      claw: 1.00,
      hurt: 0.82,
      footstep: 0.62,
      dragon: 1.00,
      boss: 1.00,
    };

    function makeSoftClipCurve(amount) {
      const n = 1024;
      const curve = new Float32Array(n);
      const k = amount || 3.2;
      for (let i = 0; i < n; i++) {
        const x = (i * 2) / n - 1;
        curve[i] = Math.tanh(x * k) / Math.tanh(k);
      }
      return curve;
    }

    function ensureContext() {
      if (ctx) {
        if (ctx.state === "suspended") {
          ctx.resume().catch(function () {});
        }
        return ctx;
      }
      const AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;

      ctx = new AC();

      // 柔和动态压缩器：防止同屏多弹幕+连吸晶石+龙吼时削波爆音
      compressor = ctx.createDynamicsCompressor();
      compressor.threshold.setValueAtTime(-14, ctx.currentTime);
      compressor.knee.setValueAtTime(18, ctx.currentTime);
      compressor.ratio.setValueAtTime(4.5, ctx.currentTime);
      compressor.attack.setValueAtTime(0.004, ctx.currentTime);
      compressor.release.setValueAtTime(0.12, ctx.currentTime);

      masterGain = ctx.createGain();
      masterGain.gain.setValueAtTime(enabled ? masterVolume : 0, ctx.currentTime);

      masterGain.connect(compressor);
      compressor.connect(ctx.destination);

      softClipCurve = makeSoftClipCurve(3.4);

      // 预生成 2.0 秒白噪与偏暖粉噪缓冲，运行期零分配
      const sr = ctx.sampleRate;
      const len = Math.floor(sr * 2.0);
      whiteBuf = ctx.createBuffer(1, len, sr);
      warmBuf = ctx.createBuffer(1, len, sr);
      const wd = whiteBuf.getChannelData(0);
      const pd = warmBuf.getChannelData(0);
      let b0 = 0, b1 = 0, b2 = 0;
      for (let i = 0; i < len; i++) {
        const w = Math.random() * 2 - 1;
        wd[i] = w;
        b0 = 0.997 * b0 + w * 0.029;
        b1 = 0.985 * b1 + w * 0.032;
        b2 = 0.950 * b2 + w * 0.048;
        pd[i] = Math.max(-1, Math.min(1, (b0 + b1 + b2 + w * 0.16) * 2.2));
      }
      return ctx;
    }

    function canPlay(key, minGapMs) {
      if (!enabled) return false;
      const c = ensureContext();
      if (!c) return false;
      const now = c.currentTime * 1000;
      const prev = lastTime[key] || -1e9;
      if (now - prev < minGapMs) return false;
      lastTime[key] = now;
      return true;
    }

    function jitter(ratio) {
      return 1 + (Math.random() * 2 - 1) * ratio;
    }

    function makeNoise(buf, t0, dur) {
      const src = ctx.createBufferSource();
      src.buffer = buf;
      const maxOffset = Math.max(0, buf.duration - dur - 0.02);
      const offset = maxOffset > 0 ? Math.random() * maxOffset : 0;
      src.start(t0, offset, dur + 0.015);
      return src;
    }

    // ------------------------------------------------------------------
    // 1. 拾取晶石升调连音（支持 small / mid / large / magnet）
    // ------------------------------------------------------------------
    function playGem(tier) {
      const kind = tier || "small";
      if (!canPlay("gem", kind === "magnet" ? 80 : 34)) return 0;

      const t = ctx.currentTime;
      const vol = mix.gem;

      if (kind === "magnet") {
        const notes = [587.33, 739.99, 880.0, 1174.66, 1479.98];
        notes.forEach(function (freq, idx) {
          const ts = t + idx * 0.042;
          const osc = ctx.createOscillator();
          const over = ctx.createOscillator();
          const g = ctx.createGain();
          osc.type = "sine";
          over.type = "triangle";
          osc.frequency.setValueAtTime(freq, ts);
          over.frequency.setValueAtTime(freq * 2.0, ts);

          g.gain.setValueAtTime(0.0001, ts);
          g.gain.linearRampToValueAtTime(0.20 * vol, ts + 0.008);
          g.gain.exponentialRampToValueAtTime(0.0001, ts + 0.28);

          const og = ctx.createGain();
          og.gain.setValueAtTime(0.28, ts);

          osc.connect(g);
          over.connect(og);
          og.connect(g);
          g.connect(masterGain);

          osc.start(ts);
          over.start(ts);
          osc.stop(ts + 0.30);
          over.stop(ts + 0.30);
        });
        gemStreak = Math.min(GEM_SCALE_SEMITONES.length - 1, gemStreak + 2);
        gemLastAt = t;
        return gemStreak;
      }

      if (t - gemLastAt > GEM_STREAK_RESET_SEC) {
        gemStreak = 0;
      } else {
        gemStreak = Math.min(GEM_SCALE_SEMITONES.length - 1, gemStreak + 1);
      }
      gemLastAt = t;

      const baseHz = kind === "large" ? 523.25 : (kind === "mid" ? 587.33 : 659.25);
      const semi = GEM_SCALE_SEMITONES[gemStreak];
      const freq = baseHz * Math.pow(2, semi / 12) * jitter(0.008);

      const decay = kind === "large" ? 0.22 : (kind === "mid" ? 0.165 : 0.13);
      const peak = (kind === "large" ? 0.23 : 0.18) * vol;

      const osc1 = ctx.createOscillator();
      osc1.type = "sine";
      osc1.frequency.setValueAtTime(freq * 0.985, t);
      osc1.frequency.exponentialRampToValueAtTime(freq, t + 0.012);

      const osc2 = ctx.createOscillator();
      osc2.type = "triangle";
      osc2.frequency.setValueAtTime(freq * (gemStreak >= 8 ? 3.0 : 2.0), t);

      const g1 = ctx.createGain();
      g1.gain.setValueAtTime(0.0001, t);
      g1.gain.linearRampToValueAtTime(peak, t + 0.004);
      g1.gain.exponentialRampToValueAtTime(0.0001, t + decay);

      const g2 = ctx.createGain();
      g2.gain.setValueAtTime(0.0001, t);
      g2.gain.linearRampToValueAtTime(peak * (gemStreak >= 8 ? 0.26 : 0.34), t + 0.003);
      g2.gain.exponentialRampToValueAtTime(0.0001, t + decay * 0.65);

      osc1.connect(g1);
      osc2.connect(g2);
      g1.connect(masterGain);
      g2.connect(masterGain);

      osc1.start(t);
      osc2.start(t);
      osc1.stop(t + decay + 0.02);
      osc2.stop(t + decay + 0.02);

      return gemStreak;
    }

    function resetGemStreak() {
      gemStreak = 0;
      gemLastAt = -999;
    }

    // ------------------------------------------------------------------
    // 2. 命中反馈（普通命中 / 暴击命中）
    // ------------------------------------------------------------------
    function playHit(opts) {
      const crit = !!(opts && opts.crit);
      if (!canPlay(crit ? "hit_crit" : "hit", crit ? 48 : 38)) return;

      const t = ctx.currentTime;
      const vol = mix.hit;
      const pj = jitter(0.09);

      const body = ctx.createOscillator();
      body.type = "triangle";
      body.frequency.setValueAtTime((crit ? 235 : 195) * pj, t);
      body.frequency.exponentialRampToValueAtTime((crit ? 72 : 62) * pj, t + 0.052);

      const bg = ctx.createGain();
      bg.gain.setValueAtTime(0.0001, t);
      bg.gain.linearRampToValueAtTime((crit ? 0.32 : 0.24) * vol, t + 0.003);
      bg.gain.exponentialRampToValueAtTime(0.0001, t + 0.068);

      body.connect(bg);
      bg.connect(masterGain);
      body.start(t);
      body.stop(t + 0.075);

      const snap = makeNoise(whiteBuf, t, 0.036);
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.setValueAtTime((crit ? 2350 : 1650) * pj, t);
      bp.Q.setValueAtTime(1.6, t);

      const ng = ctx.createGain();
      ng.gain.setValueAtTime(0.0001, t);
      ng.gain.linearRampToValueAtTime((crit ? 0.24 : 0.16) * vol, t + 0.002);
      ng.gain.exponentialRampToValueAtTime(0.0001, t + 0.035);

      snap.connect(bp);
      bp.connect(ng);
      ng.connect(masterGain);

      if (crit) {
        const ping = ctx.createOscillator();
        ping.type = "sine";
        ping.frequency.setValueAtTime(1240 * pj, t);
        ping.frequency.exponentialRampToValueAtTime(1680 * pj, t + 0.045);

        const pg = ctx.createGain();
        pg.gain.setValueAtTime(0.0001, t);
        pg.gain.linearRampToValueAtTime(0.15 * vol, t + 0.004);
        pg.gain.exponentialRampToValueAtTime(0.0001, t + 0.11);

        ping.connect(pg);
        pg.connect(masterGain);
        ping.start(t);
        ping.stop(t + 0.12);
      }
    }

    // ------------------------------------------------------------------
    // 3. 御三家武器①：潮汐水炮（水蓝史莱姆）
    // ------------------------------------------------------------------
    function playWaterCannon() {
      if (!canPlay("weapon_water", 55)) return;

      const t = ctx.currentTime;
      const vol = mix.water;
      const pj = jitter(0.07);

      const jet = makeNoise(warmBuf, t, 0.16);
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.setValueAtTime(2.5, t);
      bp.frequency.setValueAtTime(680 * pj, t);
      bp.frequency.exponentialRampToValueAtTime(2450 * pj, t + 0.055);
      bp.frequency.exponentialRampToValueAtTime(1050 * pj, t + 0.15);

      const jg = ctx.createGain();
      jg.gain.setValueAtTime(0.0001, t);
      jg.gain.linearRampToValueAtTime(0.26 * vol, t + 0.015);
      jg.gain.exponentialRampToValueAtTime(0.0001, t + 0.155);

      jet.connect(bp);
      bp.connect(jg);
      jg.connect(masterGain);

      const bub1 = ctx.createOscillator();
      bub1.type = "sine";
      bub1.frequency.setValueAtTime(390 * pj, t);
      bub1.frequency.exponentialRampToValueAtTime(980 * pj, t + 0.052);

      const bg1 = ctx.createGain();
      bg1.gain.setValueAtTime(0.0001, t);
      bg1.gain.linearRampToValueAtTime(0.22 * vol, t + 0.006);
      bg1.gain.exponentialRampToValueAtTime(0.0001, t + 0.068);

      bub1.connect(bg1);
      bg1.connect(masterGain);
      bub1.start(t);
      bub1.stop(t + 0.075);

      const t2 = t + 0.036;
      const bub2 = ctx.createOscillator();
      bub2.type = "sine";
      bub2.frequency.setValueAtTime(680 * pj, t2);
      bub2.frequency.exponentialRampToValueAtTime(1320 * pj, t2 + 0.045);

      const bg2 = ctx.createGain();
      bg2.gain.setValueAtTime(0.0001, t2);
      bg2.gain.linearRampToValueAtTime(0.13 * vol, t2 + 0.005);
      bg2.gain.exponentialRampToValueAtTime(0.0001, t2 + 0.060);

      bub2.connect(bg2);
      bg2.connect(masterGain);
      bub2.start(t2);
      bub2.stop(t2 + 0.068);

      const sub = ctx.createOscillator();
      sub.type = "sine";
      sub.frequency.setValueAtTime(220 * pj, t);
      sub.frequency.exponentialRampToValueAtTime(105 * pj, t + 0.09);

      const sg = ctx.createGain();
      sg.gain.setValueAtTime(0.0001, t);
      sg.gain.linearRampToValueAtTime(0.16 * vol, t + 0.008);
      sg.gain.exponentialRampToValueAtTime(0.0001, t + 0.095);

      sub.connect(sg);
      sg.connect(masterGain);
      sub.start(t);
      sub.stop(t + 0.10);
    }

    // ------------------------------------------------------------------
    // 4. 御三家武器②：烈焰火球（赤红龙娘）
    // ------------------------------------------------------------------
    function playFireballLaunch() {
      if (!canPlay("weapon_fire_launch", 65)) return;

      const t = ctx.currentTime;
      const vol = mix.fire;
      const pj = jitter(0.08);

      const whoosh = makeNoise(warmBuf, t, 0.22);
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.setValueAtTime(1.5, t);
      bp.frequency.setValueAtTime(280 * pj, t);
      bp.frequency.exponentialRampToValueAtTime(1080 * pj, t + 0.065);
      bp.frequency.exponentialRampToValueAtTime(340 * pj, t + 0.21);

      const wg = ctx.createGain();
      wg.gain.setValueAtTime(0.0001, t);
      wg.gain.linearRampToValueAtTime(0.32 * vol, t + 0.022);
      wg.gain.exponentialRampToValueAtTime(0.0001, t + 0.21);

      whoosh.connect(bp);
      bp.connect(wg);
      wg.connect(masterGain);

      const flare = ctx.createOscillator();
      flare.type = "sawtooth";
      flare.frequency.setValueAtTime(175 * pj, t);
      flare.frequency.exponentialRampToValueAtTime(78 * pj, t + 0.16);

      const lp = ctx.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.setValueAtTime(640 * pj, t);
      lp.frequency.exponentialRampToValueAtTime(220 * pj, t + 0.16);

      const fg = ctx.createGain();
      fg.gain.setValueAtTime(0.0001, t);
      fg.gain.linearRampToValueAtTime(0.16 * vol, t + 0.012);
      fg.gain.exponentialRampToValueAtTime(0.0001, t + 0.17);

      flare.connect(lp);
      lp.connect(fg);
      fg.connect(masterGain);
      flare.start(t);
      flare.stop(t + 0.18);
    }

    function playFireballExplode() {
      if (!canPlay("weapon_fire_boom", 70)) return;

      const t = ctx.currentTime;
      const vol = mix.fire;
      const pj = jitter(0.08);

      const boom = ctx.createOscillator();
      boom.type = "sine";
      boom.frequency.setValueAtTime(128 * pj, t);
      boom.frequency.exponentialRampToValueAtTime(38 * pj, t + 0.22);

      const bg = ctx.createGain();
      bg.gain.setValueAtTime(0.0001, t);
      bg.gain.linearRampToValueAtTime(0.38 * vol, t + 0.005);
      bg.gain.exponentialRampToValueAtTime(0.0001, t + 0.24);

      boom.connect(bg);
      bg.connect(masterGain);
      boom.start(t);
      boom.stop(t + 0.25);

      const roar = makeNoise(warmBuf, t, 0.28);
      const lp = ctx.createBiquadFilter();
      lp.type = "lowpass";
      lp.frequency.setValueAtTime(1450 * pj, t);
      lp.frequency.exponentialRampToValueAtTime(210 * pj, t + 0.26);

      const rg = ctx.createGain();
      rg.gain.setValueAtTime(0.0001, t);
      rg.gain.linearRampToValueAtTime(0.30 * vol, t + 0.008);
      rg.gain.exponentialRampToValueAtTime(0.0001, t + 0.27);

      roar.connect(lp);
      lp.connect(rg);
      rg.connect(masterGain);

      const crack = makeNoise(whiteBuf, t + 0.018, 0.055);
      const hp = ctx.createBiquadFilter();
      hp.type = "highpass";
      hp.frequency.setValueAtTime(2800, t + 0.018);

      const cg = ctx.createGain();
      cg.gain.setValueAtTime(0.0001, t + 0.018);
      cg.gain.linearRampToValueAtTime(0.11 * vol, t + 0.024);
      cg.gain.exponentialRampToValueAtTime(0.0001, t + 0.072);

      crack.connect(hp);
      hp.connect(cg);
      cg.connect(masterGain);
    }

    // ------------------------------------------------------------------
    // 5. 御三家武器③：翠影利爪（v0.2 强化锐利版：高频瞬态切割 + 寒芒利刃破空）
    // ------------------------------------------------------------------
    function triggerSharpClaw(t0, pitchMul, gainMul) {
      const vol = mix.claw * gainMul;

      // (a) 极瞬态高频撕裂咬口（4.5k~9kHz，奠定刀爪切入的“唰！”锐度）
      const bite = makeNoise(whiteBuf, t0, 0.034);
      const hpBite = ctx.createBiquadFilter();
      hpBite.type = "highpass";
      hpBite.frequency.setValueAtTime(4400 * pitchMul, t0);

      const bg = ctx.createGain();
      bg.gain.setValueAtTime(0.0001, t0);
      bg.gain.linearRampToValueAtTime(0.30 * vol, t0 + 0.002);
      bg.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.032);

      bite.connect(hpBite);
      hpBite.connect(bg);
      bg.connect(masterGain);

      // (b) 窄带高速下扫利风（6800Hz -> 1450Hz，紧实锋锐不发散）
      const slice = makeNoise(whiteBuf, t0, 0.086);
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.setValueAtTime(4.0, t0);
      bp.frequency.setValueAtTime(6800 * pitchMul, t0);
      bp.frequency.exponentialRampToValueAtTime(1450 * pitchMul, t0 + 0.078);

      const sg = ctx.createGain();
      sg.gain.setValueAtTime(0.0001, t0);
      sg.gain.linearRampToValueAtTime(0.34 * vol, t0 + 0.004);
      sg.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.082);

      slice.connect(bp);
      bp.connect(sg);
      sg.connect(masterGain);

      // (c) 锋锐寒芒金石刃鸣（双失谐高频锯齿 + 三角泛音急速下滑，制造“铮-唰！”的剃刀感）
      const blade1 = ctx.createOscillator();
      blade1.type = "sawtooth";
      blade1.frequency.setValueAtTime(3250 * pitchMul, t0);
      blade1.frequency.exponentialRampToValueAtTime(920 * pitchMul, t0 + 0.062);

      const blade2 = ctx.createOscillator();
      blade2.type = "triangle";
      blade2.frequency.setValueAtTime(4720 * pitchMul, t0);
      blade2.frequency.exponentialRampToValueAtTime(1780 * pitchMul, t0 + 0.055);

      const bhp = ctx.createBiquadFilter();
      bhp.type = "highpass";
      bhp.frequency.setValueAtTime(1550 * pitchMul, t0);

      const eg = ctx.createGain();
      eg.gain.setValueAtTime(0.0001, t0);
      eg.gain.linearRampToValueAtTime(0.19 * vol, t0 + 0.0025);
      eg.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.068);

      blade1.connect(bhp);
      blade2.connect(bhp);
      bhp.connect(eg);
      eg.connect(masterGain);

      blade1.start(t0);
      blade2.start(t0);
      blade1.stop(t0 + 0.075);
      blade2.stop(t0 + 0.075);
    }

    function playClawSlash(doubleCross) {
      const isDouble = doubleCross !== false;
      if (!canPlay("weapon_claw", 70)) return;

      const t = ctx.currentTime;
      const pj = jitter(0.05);
      triggerSharpClaw(t, pj, 0.96);
      if (isDouble) {
        // 第二段交叉划击（+80ms，音高抬升 22% 更凌厉利落）
        triggerSharpClaw(t + 0.080, pj * 1.22, 1.05);
      }
    }

    // ------------------------------------------------------------------
    // 6. 主角受击（v0.2 改版：女性小声气声娇喘 / 柔弱痛呼，共振峰人声合成）
    // ------------------------------------------------------------------
    function playHeroHurt() {
      if (!canPlay("hero_hurt", 210)) return;

      const t = ctx.currentTime;
      const vol = mix.hurt;

      // 3 种柔和女声轻喘轮廓轮换（"啊~" / "唔~" / "呀~"），柔弱轻声、不过度喧闹
      const profiles = [
        // 变体 0：轻柔 "啊~"（轻微惊愕微抬 -> 气声柔滑落下）
        { f0Start: 500, f0Peak: 585, f0End: 410, dur: 0.25, f1: 860, f2: 1580, f3: 3050, breath: 0.22 },
        // 变体 1：小声 "唔~"（略收口娇弱短喘）
        { f0Start: 470, f0Peak: 535, f0End: 385, dur: 0.22, f1: 680, f2: 1340, f3: 2900, breath: 0.26 },
        // 变体 2：轻呼 "呀~"（偏亮纤细少女音短喘）
        { f0Start: 545, f0Peak: 635, f0End: 445, dur: 0.23, f1: 910, f2: 1860, f3: 3250, breath: 0.20 },
      ];
      const p = profiles[hurtVariantIdx % profiles.length];
      hurtVariantIdx++;
      const pj = jitter(0.035);

      // (a) 极轻柔的受击碰触底音（保留一点点“被打到了”的物理触感，绝不抢戏）
      const tap = ctx.createOscillator();
      tap.type = "sine";
      tap.frequency.setValueAtTime(118, t);
      tap.frequency.exponentialRampToValueAtTime(58, t + 0.055);
      const tapG = ctx.createGain();
      tapG.gain.setValueAtTime(0.0001, t);
      tapG.gain.linearRampToValueAtTime(0.11 * vol, t + 0.004);
      tapG.gain.exponentialRampToValueAtTime(0.0001, t + 0.062);
      tap.connect(tapG);
      tapG.connect(masterGain);
      tap.start(t);
      tap.stop(t + 0.07);

      // (b) 声带源：柔化锯齿（模拟少女声门谐波）+ 纯正弦基频 + 细微轻颤
      const vocalBus = ctx.createGain();
      vocalBus.gain.setValueAtTime(1.0, t);

      const glottis = ctx.createOscillator();
      glottis.type = "sawtooth";
      const pure = ctx.createOscillator();
      pure.type = "sine";

      const f0s = p.f0Start * pj;
      const f0p = p.f0Peak * pj;
      const f0e = p.f0End * pj;

      [glottis, pure].forEach(function (osc) {
        osc.frequency.setValueAtTime(f0s, t);
        osc.frequency.exponentialRampToValueAtTime(f0p, t + 0.038);
        osc.frequency.exponentialRampToValueAtTime(f0e, t + p.dur);
      });

      // 细腻柔弱的颤音（6.5Hz）
      const vib = ctx.createOscillator();
      vib.type = "sine";
      vib.frequency.setValueAtTime(6.6, t);
      const vibDepth = ctx.createGain();
      vibDepth.gain.setValueAtTime(7.5, t);
      vib.connect(vibDepth);
      vibDepth.connect(glottis.frequency);
      vibDepth.connect(pure.frequency);

      // 柔化锯齿毛刺，保留丝滑少女嗓音质感
      const glotLP = ctx.createBiquadFilter();
      glotLP.type = "lowpass";
      glotLP.frequency.setValueAtTime(2400, t);
      const glotG = ctx.createGain();
      glotG.gain.setValueAtTime(0.55, t);
      const pureG = ctx.createGain();
      pureG.gain.setValueAtTime(0.58, t);

      glottis.connect(glotLP);
      glotLP.connect(glotG);
      glotG.connect(vocalBus);
      pure.connect(pureG);
      pureG.connect(vocalBus);

      // (c) 气声呼吸层（娇喘的关键！先有一丝 15ms 轻吸气/破气，再伴随发声缓缓吐气）
      const breathSrc = makeNoise(warmBuf, t, p.dur + 0.06);
      const breathHP = ctx.createBiquadFilter();
      breathHP.type = "highpass";
      breathHP.frequency.setValueAtTime(950, t);
      const breathG = ctx.createGain();
      breathG.gain.setValueAtTime(0.0001, t);
      breathG.gain.linearRampToValueAtTime(p.breath, t + 0.024);
      breathG.gain.exponentialRampToValueAtTime(p.breath * 0.45, t + p.dur * 0.72);
      breathG.gain.exponentialRampToValueAtTime(0.0001, t + p.dur + 0.055);

      breathSrc.connect(breathHP);
      breathHP.connect(breathG);
      breathG.connect(vocalBus);

      // (d) 3 组平行女性口腔共振峰滤波器（F1/F2/F3）塑造真实少女元音
      const outG = ctx.createGain();
      outG.gain.setValueAtTime(0.0001, t);
      outG.gain.linearRampToValueAtTime(0.36 * vol, t + 0.022);
      outG.gain.exponentialRampToValueAtTime(0.20 * vol, t + p.dur * 0.55);
      outG.gain.exponentialRampToValueAtTime(0.0001, t + p.dur + 0.045);

      const formants = [
        { f: p.f1 * pj, q: 4.8, g: 1.00 },
        { f: p.f2 * pj, q: 6.5, g: 0.72 },
        { f: p.f3 * pj, q: 7.5, g: 0.28 },
      ];
      formants.forEach(function (fm) {
        const bp = ctx.createBiquadFilter();
        bp.type = "bandpass";
        bp.frequency.setValueAtTime(fm.f, t);
        // 尾音略微收口柔和淡去
        bp.frequency.exponentialRampToValueAtTime(fm.f * 0.90, t + p.dur);
        bp.Q.setValueAtTime(fm.q, t);

        const fg = ctx.createGain();
        fg.gain.setValueAtTime(fm.g, t);

        vocalBus.connect(bp);
        bp.connect(fg);
        fg.connect(outG);
      });

      // 补一点极轻柔的高频气丝光泽，让娇喘更贴耳自然
      const airTail = makeNoise(whiteBuf, t + 0.02, p.dur + 0.04);
      const airBP = ctx.createBiquadFilter();
      airBP.type = "bandpass";
      airBP.frequency.setValueAtTime(3400, t);
      airBP.Q.setValueAtTime(1.8, t);
      const airG = ctx.createGain();
      airG.gain.setValueAtTime(0.0001, t + 0.02);
      airG.gain.linearRampToValueAtTime(0.045 * vol, t + 0.055);
      airG.gain.exponentialRampToValueAtTime(0.0001, t + p.dur + 0.055);
      airTail.connect(airBP);
      airBP.connect(airG);
      airG.connect(masterGain);

      outG.connect(masterGain);

      glottis.start(t);
      pure.start(t);
      vib.start(t);
      glottis.stop(t + p.dur + 0.06);
      pure.stop(t + p.dur + 0.06);
      vib.stop(t + p.dur + 0.06);
    }

    // ------------------------------------------------------------------
    // 7. 主角奔跑脚步声（草地 grass / 墓园石板 stone）
    // ------------------------------------------------------------------
    function playFootstep(surface) {
      if (!canPlay("footstep", 145)) return;

      const surf = surface === "stone" ? "stone" : "grass";
      const t = ctx.currentTime;
      const vol = mix.footstep;

      footParity = 1 - footParity;
      const alt = footParity ? 1.05 : 0.94;
      const pj = alt * jitter(0.06);

      if (surf === "grass") {
        const brush = makeNoise(warmBuf, t, 0.056);
        const bp = ctx.createBiquadFilter();
        bp.type = "bandpass";
        bp.Q.setValueAtTime(1.15, t);
        bp.frequency.setValueAtTime(740 * pj, t);
        bp.frequency.exponentialRampToValueAtTime(480 * pj, t + 0.052);

        const bg = ctx.createGain();
        bg.gain.setValueAtTime(0.0001, t);
        bg.gain.linearRampToValueAtTime(0.15 * vol, t + 0.010);
        bg.gain.exponentialRampToValueAtTime(0.0001, t + 0.054);

        brush.connect(bp);
        bp.connect(bg);
        bg.connect(masterGain);

        const heel = ctx.createOscillator();
        heel.type = "sine";
        heel.frequency.setValueAtTime(105 * pj, t);
        heel.frequency.exponentialRampToValueAtTime(52 * pj, t + 0.032);

        const hg = ctx.createGain();
        hg.gain.setValueAtTime(0.0001, t);
        hg.gain.linearRampToValueAtTime(0.11 * vol, t + 0.004);
        hg.gain.exponentialRampToValueAtTime(0.0001, t + 0.035);

        heel.connect(hg);
        hg.connect(masterGain);
        heel.start(t);
        heel.stop(t + 0.040);
      } else {
        const tap = makeNoise(whiteBuf, t, 0.028);
        const bp = ctx.createBiquadFilter();
        bp.type = "bandpass";
        bp.Q.setValueAtTime(2.3, t);
        bp.frequency.setValueAtTime(1620 * pj, t);

        const tg = ctx.createGain();
        tg.gain.setValueAtTime(0.0001, t);
        tg.gain.linearRampToValueAtTime(0.14 * vol, t + 0.002);
        tg.gain.exponentialRampToValueAtTime(0.0001, t + 0.026);

        tap.connect(bp);
        bp.connect(tg);
        tg.connect(masterGain);

        const heel = ctx.createOscillator();
        heel.type = "triangle";
        heel.frequency.setValueAtTime(175 * pj, t);
        heel.frequency.exponentialRampToValueAtTime(84 * pj, t + 0.036);

        const hg = ctx.createGain();
        hg.gain.setValueAtTime(0.0001, t);
        hg.gain.linearRampToValueAtTime(0.13 * vol, t + 0.003);
        hg.gain.exponentialRampToValueAtTime(0.0001, t + 0.038);

        heel.connect(hg);
        hg.connect(masterGain);
        heel.start(t);
        heel.stop(t + 0.042);
      }
    }

    function stepRunLoop(dt, isMoving, surface, stepInterval) {
      const interval = stepInterval || 0.312;
      if (!isMoving) {
        footTimer = interval * 0.74;
        return;
      }
      footTimer += dt;
      if (footTimer >= interval) {
        footTimer -= interval;
        playFootstep(surface);
      }
    }

    // ------------------------------------------------------------------
    // 8. 新增：稀有龙娘变身真龙 · 巨龙咆哮（red 赤焰红龙 / blue 冰翼蓝龙）
    // ------------------------------------------------------------------
    function playDragonRoar(variant) {
      const isBlue = variant === "blue";
      if (!canPlay("dragon_roar", 350)) return;

      const t = ctx.currentTime;
      const vol = mix.dragon;
      const pitchScale = (isBlue ? 1.10 : 0.94) * jitter(0.03);
      const dur = 1.28;

      // (a) 胸腔震颤次低音（巨兽压迫感地基）
      const sub = ctx.createOscillator();
      sub.type = "sawtooth";
      sub.frequency.setValueAtTime(84 * pitchScale, t);
      sub.frequency.exponentialRampToValueAtTime(118 * pitchScale, t + 0.20);
      sub.frequency.exponentialRampToValueAtTime(52 * pitchScale, t + dur);

      const subLP = ctx.createBiquadFilter();
      subLP.type = "lowpass";
      subLP.frequency.setValueAtTime(290, t);

      const subG = ctx.createGain();
      subG.gain.setValueAtTime(0.0001, t);
      subG.gain.linearRampToValueAtTime(0.36 * vol, t + 0.09);
      subG.gain.setValueAtTime(0.34 * vol, t + 0.48);
      subG.gain.exponentialRampToValueAtTime(0.0001, t + dur);

      sub.connect(subLP);
      subLP.connect(subG);
      subG.connect(masterGain);
      sub.start(t);
      sub.stop(t + dur + 0.05);

      // (b) 龙喉撕裂嘶吼核心：双锯齿 + 38Hz 喉部粗糙颗粒调制 + 软失真 + 张口双共振峰
      const roarSrc1 = ctx.createOscillator();
      roarSrc1.type = "sawtooth";
      roarSrc1.frequency.setValueAtTime(175 * pitchScale, t);
      roarSrc1.frequency.exponentialRampToValueAtTime(325 * pitchScale, t + 0.22);
      roarSrc1.frequency.exponentialRampToValueAtTime(255 * pitchScale, t + 0.56);
      roarSrc1.frequency.exponentialRampToValueAtTime(125 * pitchScale, t + dur);

      const roarSrc2 = ctx.createOscillator();
      roarSrc2.type = "sawtooth";
      roarSrc2.frequency.setValueAtTime(175 * pitchScale * 1.49, t); // 粗粝五度野兽和声
      roarSrc2.frequency.exponentialRampToValueAtTime(325 * pitchScale * 1.49, t + 0.22);
      roarSrc2.frequency.exponentialRampToValueAtTime(125 * pitchScale * 1.49, t + dur);

      // 喉结粗粝震颤 LFO（"GRRRR-AAAHH!" 灵魂）
      const raspLFO = ctx.createOscillator();
      raspLFO.type = "triangle";
      raspLFO.frequency.setValueAtTime(isBlue ? 46 : 36, t);
      raspLFO.frequency.linearRampToValueAtTime(isBlue ? 32 : 24, t + dur);
      const raspDepth = ctx.createGain();
      raspDepth.gain.setValueAtTime(34 * pitchScale, t);
      raspLFO.connect(raspDepth);
      raspDepth.connect(roarSrc1.frequency);
      raspDepth.connect(roarSrc2.frequency);

      const shaper = ctx.createWaveShaper();
      shaper.curve = softClipCurve;
      shaper.oversample = "2x";

      const roarMix = ctx.createGain();
      roarMix.gain.setValueAtTime(0.0001, t);
      roarMix.gain.linearRampToValueAtTime(0.32 * vol, t + 0.14);
      roarMix.gain.setValueAtTime(0.30 * vol, t + 0.52);
      roarMix.gain.exponentialRampToValueAtTime(0.0001, t + dur);

      const g2Scale = ctx.createGain();
      g2Scale.gain.setValueAtTime(0.42, t);
      roarSrc1.connect(shaper);
      roarSrc2.connect(g2Scale);
      g2Scale.connect(shaper);

      // 巨龙张口共振峰（随张嘴由暗变亮再回落）
      const f1 = ctx.createBiquadFilter();
      f1.type = "bandpass";
      f1.Q.setValueAtTime(2.3, t);
      f1.frequency.setValueAtTime(380 * pitchScale, t);
      f1.frequency.exponentialRampToValueAtTime(790 * pitchScale, t + 0.24);
      f1.frequency.exponentialRampToValueAtTime(420 * pitchScale, t + dur);

      const f2 = ctx.createBiquadFilter();
      f2.type = "bandpass";
      f2.Q.setValueAtTime(2.8, t);
      f2.frequency.setValueAtTime(1050 * pitchScale, t);
      f2.frequency.exponentialRampToValueAtTime(2050 * pitchScale, t + 0.26);
      f2.frequency.exponentialRampToValueAtTime(920 * pitchScale, t + dur);

      shaper.connect(f1);
      shaper.connect(f2);
      f1.connect(roarMix);
      f2.connect(roarMix);
      roarMix.connect(masterGain);

      // (c) 巨龙吐息气流咆哮（高能量噪声包络）
      const blast = makeNoise(warmBuf, t, dur + 0.08);
      const blastBP = ctx.createBiquadFilter();
      blastBP.type = "bandpass";
      blastBP.Q.setValueAtTime(1.4, t);
      blastBP.frequency.setValueAtTime(isBlue ? 1200 : 620, t);
      blastBP.frequency.exponentialRampToValueAtTime(isBlue ? 3100 : 1850, t + 0.24);
      blastBP.frequency.exponentialRampToValueAtTime(isBlue ? 780 : 320, t + dur);

      const blastG = ctx.createGain();
      blastG.gain.setValueAtTime(0.0001, t);
      blastG.gain.linearRampToValueAtTime(0.34 * vol, t + 0.12);
      blastG.gain.exponentialRampToValueAtTime(0.24 * vol, t + 0.58);
      blastG.gain.exponentialRampToValueAtTime(0.0001, t + dur + 0.06);

      blast.connect(blastBP);
      blastBP.connect(blastG);
      blastG.connect(masterGain);

      // (d) 属性尾韵区分：红龙=烈焰爆轰冲击，蓝龙=凛冽寒风冰晶碎裂
      if (!isBlue) {
        const boom = ctx.createOscillator();
        boom.type = "sine";
        boom.frequency.setValueAtTime(115, t);
        boom.frequency.exponentialRampToValueAtTime(34, t + 0.34);
        const bg = ctx.createGain();
        bg.gain.setValueAtTime(0.0001, t);
        bg.gain.linearRampToValueAtTime(0.32 * vol, t + 0.02);
        bg.gain.exponentialRampToValueAtTime(0.0001, t + 0.38);
        boom.connect(bg);
        bg.connect(masterGain);
        boom.start(t);
        boom.stop(t + 0.40);
      } else {
        // 寒冰龙觉醒伴随 4 粒清冽高频冰晶碎裂闪烁
        [0.06, 0.16, 0.29, 0.44].forEach(function (delay, idx) {
          const ti = t + delay;
          const ice = ctx.createOscillator();
          ice.type = "triangle";
          const f = (1950 + idx * 420) * jitter(0.05);
          ice.frequency.setValueAtTime(f, ti);
          ice.frequency.exponentialRampToValueAtTime(f * 1.18, ti + 0.09);

          const ig = ctx.createGain();
          ig.gain.setValueAtTime(0.0001, ti);
          ig.gain.linearRampToValueAtTime(0.11 * vol, ti + 0.006);
          ig.gain.exponentialRampToValueAtTime(0.0001, ti + 0.18);

          ice.connect(ig);
          ig.connect(masterGain);
          ice.start(ti);
          ice.stop(ti + 0.20);
        });
      }

      roarSrc1.start(t);
      roarSrc2.start(t);
      raspLFO.start(t);
      roarSrc1.stop(t + dur + 0.05);
      roarSrc2.stop(t + dur + 0.05);
      raspLFO.stop(t + dur + 0.05);
    }

    // ------------------------------------------------------------------
    // 9. 新增：灾厄 BOSS「血月冥镰·莉莉丝」攻击音效三件套
    // ------------------------------------------------------------------

    // 9a. 二阶段冥镰举镰预警蓄力（匹配 0.78s 地面红轨蓄力帧 0..2）
    function playBossScytheCharge() {
      if (!canPlay("boss_charge", 260)) return;

      const t = ctx.currentTime;
      const vol = mix.boss;
      const dur = 0.72;

      // 暗红血月魔力倒吸聚能音（锯齿低通渐亮 + 音高攀升）
      const hum = ctx.createOscillator();
      hum.type = "sawtooth";
      hum.frequency.setValueAtTime(115, t);
      hum.frequency.exponentialRampToValueAtTime(340, t + dur);

      const hum2 = ctx.createOscillator();
      hum2.type = "triangle";
      hum2.frequency.setValueAtTime(172, t); // 哥特五度张力
      hum2.frequency.exponentialRampToValueAtTime(512, t + dur);

      const lp = ctx.createBiquadFilter();
      lp.type = "lowpass";
      lp.Q.setValueAtTime(3.2, t);
      lp.frequency.setValueAtTime(280, t);
      lp.frequency.exponentialRampToValueAtTime(2400, t + dur);

      const hg = ctx.createGain();
      hg.gain.setValueAtTime(0.0001, t);
      hg.gain.exponentialRampToValueAtTime(0.24 * vol, t + dur * 0.88);
      hg.gain.exponentialRampToValueAtTime(0.0001, t + dur + 0.04);

      hum.connect(lp);
      hum2.connect(lp);
      lp.connect(hg);
      hg.connect(masterGain);

      // 巨镰寒铁摩擦渐强锋鸣（提醒玩家即将重斩！）
      const scrape = makeNoise(whiteBuf, t, dur);
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.setValueAtTime(5.5, t);
      bp.frequency.setValueAtTime(1400, t);
      bp.frequency.exponentialRampToValueAtTime(4200, t + dur);

      const sg = ctx.createGain();
      sg.gain.setValueAtTime(0.0001, t);
      sg.gain.exponentialRampToValueAtTime(0.16 * vol, t + dur * 0.90);
      sg.gain.exponentialRampToValueAtTime(0.0001, t + dur + 0.02);

      scrape.connect(bp);
      bp.connect(sg);
      sg.connect(masterGain);

      hum.start(t);
      hum2.start(t);
      hum.stop(t + dur + 0.06);
      hum2.stop(t + dur + 0.06);
    }

    // 9b. 二阶段冥镰过顶重斩 + 释放暗红弯月斩波（匹配 F4 刀光顶点）
    function playBossScytheSlash() {
      if (!canPlay("boss_slash", 140)) return;

      const t = ctx.currentTime;
      const vol = mix.boss;
      const pj = jitter(0.04);

      // (a) 重型死神巨镰破空劈斩（宽频强力下扫风压）
      const cleave = makeNoise(warmBuf, t, 0.36);
      const cbp = ctx.createBiquadFilter();
      cbp.type = "bandpass";
      cbp.Q.setValueAtTime(1.6, t);
      cbp.frequency.setValueAtTime(3400 * pj, t);
      cbp.frequency.exponentialRampToValueAtTime(360 * pj, t + 0.28);

      const cg = ctx.createGain();
      cg.gain.setValueAtTime(0.0001, t);
      cg.gain.linearRampToValueAtTime(0.42 * vol, t + 0.012);
      cg.gain.exponentialRampToValueAtTime(0.0001, t + 0.35);

      cleave.connect(cbp);
      cbp.connect(cg);
      cg.connect(masterGain);

      // (b) 高频锋利镰刃冷光撕裂（叠加刀锋锐度）
      const edge = makeNoise(whiteBuf, t, 0.14);
      const ehp = ctx.createBiquadFilter();
      ehp.type = "highpass";
      ehp.frequency.setValueAtTime(3600 * pj, t);
      const eg = ctx.createGain();
      eg.gain.setValueAtTime(0.0001, t);
      eg.gain.linearRampToValueAtTime(0.24 * vol, t + 0.004);
      eg.gain.exponentialRampToValueAtTime(0.0001, t + 0.13);
      edge.connect(ehp);
      ehp.connect(eg);
      eg.connect(masterGain);

      // (c) 重镰震地/血月冲击低频重锤
      const slam = ctx.createOscillator();
      slam.type = "sine";
      slam.frequency.setValueAtTime(155 * pj, t);
      slam.frequency.exponentialRampToValueAtTime(38 * pj, t + 0.32);

      const slg = ctx.createGain();
      slg.gain.setValueAtTime(0.0001, t);
      slg.gain.linearRampToValueAtTime(0.44 * vol, t + 0.008);
      slg.gain.exponentialRampToValueAtTime(0.0001, t + 0.36);

      slam.connect(slg);
      slg.connect(masterGain);
      slam.start(t);
      slam.stop(t + 0.38);

      // (d) 冥镰暗红弯月斩波离弦鸣响（非谐波寒铁双音 + 猩红能量尾啸）
      const ring1 = ctx.createOscillator();
      ring1.type = "sawtooth";
      ring1.frequency.setValueAtTime(760 * pj, t);
      ring1.frequency.exponentialRampToValueAtTime(290 * pj, t + 0.42);

      const ring2 = ctx.createOscillator();
      ring2.type = "triangle";
      ring2.frequency.setValueAtTime(1185 * pj, t); // 非整数倍泛音 -> 死神镰刀金属冷鸣
      ring2.frequency.exponentialRampToValueAtTime(620 * pj, t + 0.45);

      const rbp = ctx.createBiquadFilter();
      rbp.type = "bandpass";
      rbp.Q.setValueAtTime(2.6, t);
      rbp.frequency.setValueAtTime(1450 * pj, t);
      rbp.frequency.exponentialRampToValueAtTime(520 * pj, t + 0.44);

      const rg = ctx.createGain();
      rg.gain.setValueAtTime(0.0001, t);
      rg.gain.linearRampToValueAtTime(0.24 * vol, t + 0.010);
      rg.gain.exponentialRampToValueAtTime(0.0001, t + 0.46);

      ring1.connect(rbp);
      ring2.connect(rbp);
      rbp.connect(rg);
      rg.connect(masterGain);

      ring1.start(t);
      ring2.start(t);
      ring1.stop(t + 0.48);
      ring2.stop(t + 0.48);
    }

    // 9c. 一/二阶段通用：血月弹幕环释放（暗黑哥特法术星爆扩散）
    function playBossBarrage() {
      if (!canPlay("boss_barrage", 160)) return;

      const t = ctx.currentTime;
      const vol = mix.boss;
      const pj = jitter(0.05);

      // 猩红法阵低频脉动展开
      const pulse = ctx.createOscillator();
      pulse.type = "triangle";
      pulse.frequency.setValueAtTime(210 * pj, t);
      pulse.frequency.exponentialRampToValueAtTime(72 * pj, t + 0.28);

      const pg = ctx.createGain();
      pg.gain.setValueAtTime(0.0001, t);
      pg.gain.linearRampToValueAtTime(0.30 * vol, t + 0.012);
      pg.gain.exponentialRampToValueAtTime(0.0001, t + 0.30);

      pulse.connect(pg);
      pg.connect(masterGain);
      pulse.start(t);
      pulse.stop(t + 0.32);

      // 三颗快速交错血月魔弹射出回响（暗黑小调音程：D5 -> F5 -> A#5）
      const freqs = [587.33, 698.46, 932.33];
      freqs.forEach(function (f, i) {
        const ti = t + i * 0.032;
        const orb = ctx.createOscillator();
        orb.type = "sine";
        orb.frequency.setValueAtTime(f * pj * 1.15, ti);
        orb.frequency.exponentialRampToValueAtTime(f * pj * 0.72, ti + 0.16);

        const over = ctx.createOscillator();
        over.type = "sawtooth";
        over.frequency.setValueAtTime(f * pj * 0.5, ti);

        const lp = ctx.createBiquadFilter();
        lp.type = "lowpass";
        lp.frequency.setValueAtTime(1600, ti);
        lp.frequency.exponentialRampToValueAtTime(420, ti + 0.16);

        const og = ctx.createGain();
        og.gain.setValueAtTime(0.0001, ti);
        og.gain.linearRampToValueAtTime(0.16 * vol, ti + 0.008);
        og.gain.exponentialRampToValueAtTime(0.0001, ti + 0.19);

        orb.connect(og);
        over.connect(lp);
        lp.connect(og);
        og.connect(masterGain);

        orb.start(ti);
        over.start(ti);
        orb.stop(ti + 0.21);
        over.stop(ti + 0.21);
      });

      // 魔力扩散轻盈猩红风尾
      const mist = makeNoise(warmBuf, t, 0.24);
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.Q.setValueAtTime(2.0, t);
      bp.frequency.setValueAtTime(1650 * pj, t);
      bp.frequency.exponentialRampToValueAtTime(580 * pj, t + 0.22);

      const mg = ctx.createGain();
      mg.gain.setValueAtTime(0.0001, t);
      mg.gain.linearRampToValueAtTime(0.18 * vol, t + 0.020);
      mg.gain.exponentialRampToValueAtTime(0.0001, t + 0.23);

      mist.connect(bp);
      bp.connect(mg);
      mg.connect(masterGain);
    }

    // ------------------------------------------------------------------
    // 控制接口
    // ------------------------------------------------------------------
    return {
      unlock: function () {
        ensureContext();
      },
      setEnabled: function (flag) {
        enabled = !!flag;
        if (ctx && masterGain) {
          masterGain.gain.setTargetAtTime(enabled ? masterVolume : 0, ctx.currentTime, 0.015);
        }
      },
      isEnabled: function () {
        return enabled;
      },
      setVolume: function (v) {
        masterVolume = Math.max(0, Math.min(1, Number(v) || 0));
        if (ctx && masterGain && enabled) {
          masterGain.gain.setTargetAtTime(masterVolume, ctx.currentTime, 0.015);
        }
      },
      getVolume: function () {
        return masterVolume;
      },
      mix: mix,
      playGem: playGem,
      resetGemStreak: resetGemStreak,
      getGemStreak: function () {
        return gemStreak;
      },
      playHit: playHit,
      playWaterCannon: playWaterCannon,
      playFireballLaunch: playFireballLaunch,
      playFireballExplode: playFireballExplode,
      playClawSlash: playClawSlash,
      playHeroHurt: playHeroHurt,
      playFootstep: playFootstep,
      stepRunLoop: stepRunLoop,
      playDragonRoar: playDragonRoar,
      playBossScytheCharge: playBossScytheCharge,
      playBossScytheSlash: playBossScytheSlash,
      playBossBarrage: playBossBarrage,
    };
  }

  global.SFX = createSFXEngine();
})(window);
