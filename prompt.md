RSI: //@version=6
indicator(title="RSI + EMAs + SMAs", timeframe="", timeframe_gaps=true, overlay=false)

//-------------------------------
// RSI Inputs
//-------------------------------
len = input.int(title="RSI Period", defval=14, minval=1)
src = input.source(title="RSI Source", defval=close)

lbR = input.int(title="Pivot Lookback Right", defval=5)
lbL = input.int(title="Pivot Lookback Left", defval=5)

rangeUpper = input.int(title="Max Lookback Range", defval=60)
rangeLower = input.int(title="Min Lookback Range", defval=5)

plotBull = input.bool(title="Plot Bullish", defval=true)
plotHiddenBull = input.bool(title="Plot Hidden Bullish", defval=true)
plotBear = input.bool(title="Plot Bearish", defval=true)
plotHiddenBear = input.bool(title="Plot Hidden Bearish", defval=true)

//-------------------------------
// Colors
//-------------------------------
bullColor = color.green
bearColor = color.red
hiddenBullColor = color.new(color.green, 50)
hiddenBearColor = color.new(color.red, 50)
noneColor = color.new(color.white, 100)
textColor = color.white

//-------------------------------
// EMA SETTINGS
//-------------------------------
showEma1 = input.bool(true, "Show EMA 1")
emaLen1  = input.int(11, "EMA 1 Length")
emaCol1  = input.color(color.orange, "EMA 1 Color")

showEma2 = input.bool(true, "Show EMA 2")
emaLen2  = input.int(22, "EMA 2 Length")
emaCol2  = input.color(color.yellow, "EMA 2 Color")

showEma3 = input.bool(true, "Show EMA 3")
emaLen3  = input.int(50, "EMA 3 Length")
emaCol3  = input.color(color.aqua, "EMA 3 Color")

showEma4 = input.bool(true, "Show EMA 4")
emaLen4  = input.int(200, "EMA 4 Length")
emaCol4  = input.color(color.fuchsia, "EMA 4 Color")

ema1 = ta.ema(close, emaLen1)
ema2 = ta.ema(close, emaLen2)
ema3 = ta.ema(close, emaLen3)
ema4 = ta.ema(close, emaLen4)

plot(showEma1 ? ema1 : na, title="EMA 1", linewidth=2, color=emaCol1, force_overlay=true)
plot(showEma2 ? ema2 : na, title="EMA 2", linewidth=2, color=emaCol2, force_overlay=true)
plot(showEma3 ? ema3 : na, title="EMA 3", linewidth=2, color=emaCol3, force_overlay=true)
plot(showEma4 ? ema4 : na, title="EMA 4", linewidth=2, color=emaCol4, force_overlay=true)

//-------------------------------
// SMA SETTINGS
//-------------------------------
showSma1 = input.bool(false, "Show SMA 1")
smaLen1  = input.int(20, "SMA 1 Length")
smaCol1  = input.color(color.blue, "SMA 1 Color")

showSma2 = input.bool(false, "Show SMA 2")
smaLen2  = input.int(50, "SMA 2 Length")
smaCol2  = input.color(color.teal, "SMA 2 Color")

showSma3 = input.bool(false, "Show SMA 3")
smaLen3  = input.int(100, "SMA 3 Length")
smaCol3  = input.color(color.purple, "SMA 3 Color")

showSma4 = input.bool(false, "Show SMA 4")
smaLen4  = input.int(200, "SMA 4 Length")
smaCol4  = input.color(color.gray, "SMA 4 Color")

sma1 = ta.sma(close, smaLen1)
sma2 = ta.sma(close, smaLen2)
sma3 = ta.sma(close, smaLen3)
sma4 = ta.sma(close, smaLen4)

plot(showSma1 ? sma1 : na, title="SMA 1", linewidth=2, color=smaCol1, force_overlay=true)
plot(showSma2 ? sma2 : na, title="SMA 2", linewidth=2, color=smaCol2, force_overlay=true)
plot(showSma3 ? sma3 : na, title="SMA 3", linewidth=2, color=smaCol3, force_overlay=true)
plot(showSma4 ? sma4 : na, title="SMA 4", linewidth=2, color=smaCol4, force_overlay=true)

//-------------------------------
// RSI
//-------------------------------
osc = ta.rsi(src, len)
plot(osc, title="RSI", color=color.new(#2962FF, 0), linewidth=2)

hline50 = hline(50, title="Middle Line", color=#787B86, linestyle=hline.style_dotted)
obLine = hline(70, title="Overbought", color=#787B86, linestyle=hline.style_dotted)
osLine = hline(30, title="Oversold", color=#787B86, linestyle=hline.style_dotted)

fill(obLine, osLine, color=color.rgb(33,150,243,90), title="Background")

//-------------------------------
// Pivot Detection
//-------------------------------
pl = ta.pivotlow(osc, lbL, lbR)
ph = ta.pivothigh(osc, lbL, lbR)

plFound = not na(pl)
phFound = not na(ph)

_inRange(cond) =>
    bars = ta.barssince(cond)
    rangeLower <= bars and bars <= rangeUpper

//-------------------------------
// Regular Bullish
//-------------------------------
inRangePl = _inRange(plFound[1])
oscHL = osc[lbR] > ta.valuewhen(plFound, osc[lbR], 1) and inRangePl
priceLL = low[lbR] < ta.valuewhen(plFound, low[lbR], 1)

bullCondAlert = priceLL and oscHL and plFound
bullCond = plotBull and bullCondAlert

plot(plFound ? osc[lbR] : na, linewidth=2, color=bullCond ? bullColor : noneColor, offset=-lbR)
plotshape(bullCond ? osc[lbR] : na, text="Bull", style=shape.labelup, location=location.absolute, color=bullColor, textcolor=textColor, offset=-lbR)

//-------------------------------
// Hidden Bullish
//-------------------------------
oscLL = osc[lbR] < ta.valuewhen(plFound, osc[lbR], 1) and inRangePl
priceHL = low[lbR] > ta.valuewhen(plFound, low[lbR], 1)

hiddenBullCondAlert = priceHL and oscLL and plFound
hiddenBullCond = plotHiddenBull and hiddenBullCondAlert

plot(plFound ? osc[lbR] : na, linewidth=2, color=hiddenBullCond ? hiddenBullColor : noneColor, offset=-lbR)
plotshape(hiddenBullCond ? osc[lbR] : na, text="H Bull", style=shape.labelup, location=location.absolute, color=bullColor, textcolor=textColor, offset=-lbR)

//-------------------------------
// Regular Bearish
//-------------------------------
inRangePh = _inRange(phFound[1])
oscLH = osc[lbR] < ta.valuewhen(phFound, osc[lbR], 1) and inRangePh
priceHH = high[lbR] > ta.valuewhen(phFound, high[lbR], 1)

bearCondAlert = priceHH and oscLH and phFound
bearCond = plotBear and bearCondAlert

plot(phFound ? osc[lbR] : na, linewidth=2, color=bearCond ? bearColor : noneColor, offset=-lbR)
plotshape(bearCond ? osc[lbR] : na, text="Bear", style=shape.labeldown, location=location.absolute, color=bearColor, textcolor=textColor, offset=-lbR)

//-------------------------------
// Hidden Bearish
//-------------------------------
oscHH = osc[lbR] > ta.valuewhen(phFound, osc[lbR], 1) and inRangePh
priceLH = high[lbR] < ta.valuewhen(phFound, high[lbR], 1)

hiddenBearCondAlert = priceLH and oscHH and phFound
hiddenBearCond = plotHiddenBear and hiddenBearCondAlert

plot(phFound ? osc[lbR] : na, linewidth=2, color=hiddenBearCond ? hiddenBearColor : noneColor, offset=-lbR)
plotshape(hiddenBearCond ? osc[lbR] : na, text="H Bear", style=shape.labeldown, location=location.absolute, color=bearColor, textcolor=textColor, offset=-lbR)

//-------------------------------
// Alerts
//-------------------------------
alertcondition(bullCondAlert, title="Regular Bullish Divergence")
alertcondition(hiddenBullCondAlert, title="Hidden Bullish Divergence")
alertcondition(bearCondAlert, title="Regular Bearish Divergence")
alertcondition(hiddenBearCondAlert, title="Hidden Bearish Divergence")




MACD:  // This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
// © undershot
// Free Trading Movement

//@version=5
indicator("MACD Divergences", overlay=false)

fast_length = input(title="Fast Length", defval=12)
slow_length = input(title="Slow Length", defval=26)
src = input(title="Source", defval=close)
signal_length = input.int(title="Signal Smoothing",  minval = 1, maxval = 50, defval = 9)

[macd, macd_s, macd_h] = ta.macd(src, fast_length, slow_length, signal_length)

col_macd = input(#2962FF, "MACD Line  ", group="Color Settings", inline="MACD")
col_signal = input(#FF6D00, "Signal Line  ", group="Color Settings", inline="Signal")
col_grow_above = input(#26A69A, "Above   Grow", group="Histogram", inline="Above")
col_fall_above = input(#B2DFDB, "Fall", group="Histogram", inline="Above")
col_grow_below = input(#FFCDD2, "Below Grow", group="Histogram", inline="Below")
col_fall_below = input(#FF5252, "Fall", group="Histogram", inline="Below")

plot(macd, title="MACD", color=col_macd)
plot(macd_s, title="Signal", color=col_signal)
plot(macd_h, title="Histogram", style=plot.style_columns, color=(macd_h>=0 ? (macd_h[1] < macd_h ? col_grow_above : col_fall_above) : (macd_h[1] < macd_h ? col_grow_below : col_fall_below)))

bullish() =>
    price_nearest = 99999.9
    macd_nearest = 0.0
    macd_nearest_idx = 0
    
    price_furthest = 99999.9
    macd_furthest = 0.0
    macd_furthest_idx = 0
    
    if (macd_h[1] < 0 and macd_h >= 0) or (macd_h[1] < 0 and barstate.islast)
        i = 1
        if barstate.islast
            i := 0
            
        while macd_h[i] < 0
            price_nearest := math.min(low[i], price_nearest)
            macd_nearest := math.min(macd_h[i], macd_nearest)
            if macd_h[i] == macd_nearest
                macd_nearest_idx := i
            i += 1
        while macd_h[i] >= 0
            i += 1
        while macd_h[i] < 0
            price_furthest := math.min(low[i], price_furthest)
            macd_furthest := math.min(macd_h[i], macd_furthest)
            if macd_h[i] == macd_furthest
                macd_furthest_idx := i
            i += 1
            
        divergence = 'none'
        if price_nearest > price_furthest == false and macd_nearest > macd_furthest == true
            divergence := 'classic'
        if price_nearest > price_furthest == true and macd_nearest > macd_furthest == false
            divergence := 'hidden'
        
        [divergence, macd_nearest_idx, macd_furthest_idx]
        

bearish() =>
    price_nearest = 0.0
    macd_nearest = 0.0
    macd_nearest_idx = 0
    
    price_furthest = 0.0
    macd_furthest = 0.0
    macd_furthest_idx = 0
    
    if (macd_h[1] > 0 and macd_h <= 0) or (macd_h[1] > 0 and barstate.islast)
        i = 1
        if barstate.islast
            i := 0
            
        while macd_h[i] > 0
            price_nearest := math.max(high[i], price_nearest)
            macd_nearest := math.max(macd_h[i], macd_nearest)
            if macd_h[i] == macd_nearest
                macd_nearest_idx := i
            i += 1
        while macd_h[i] <= 0
            i += 1
        while macd_h[i] > 0
            price_furthest := math.max(high[i], price_furthest)
            macd_furthest := math.max(macd_h[i], macd_furthest)
            if macd_h[i] == macd_furthest
                macd_furthest_idx := i
            i += 1
            
        divergence = 'none'
        if price_nearest > price_furthest == true and macd_nearest > macd_furthest == false
            divergence := 'classic'
        if price_nearest > price_furthest == false and macd_nearest > macd_furthest == true
            divergence := 'hidden'
        
        [divergence, macd_nearest_idx, macd_furthest_idx]

        
[a_divergence, a_idx_1, a_idx_2] = bullish()

if a_divergence == 'classic'
    line.new(x1=bar_index[a_idx_1], y1=macd_h[a_idx_1], x2=bar_index[a_idx_2], y2=macd_h[a_idx_2], color=color.green, width=1)
    label.new(bar_index[a_idx_2 - (a_idx_2 - a_idx_1)/2], math.max(macd_h[a_idx_1], macd_h[a_idx_2]) - (math.max(macd_h[a_idx_1], macd_h[a_idx_2]) - math.min(macd_h[a_idx_1], macd_h[a_idx_2])) / 2, color=color.green, style=label.style_label_up, text="Classic bullish", size=size.small)
    
if a_divergence == 'hidden'
    line.new(x1=bar_index[a_idx_1], y1=macd_h[a_idx_1], x2=bar_index[a_idx_2], y2=macd_h[a_idx_2], color=color.red, width=1)
    label.new(bar_index[a_idx_2 - (a_idx_2 - a_idx_1)/2], math.max(macd_h[a_idx_1], macd_h[a_idx_2]) - (math.max(macd_h[a_idx_1], macd_h[a_idx_2]) - math.min(macd_h[a_idx_1], macd_h[a_idx_2])) / 2, color=color.red, style=label.style_label_up, text="Hidden bullish", size=size.small)
    
    
[divergence, idx_1, idx_2] = bearish()

if divergence == 'hidden'
    line.new(x1=bar_index[idx_1], y1=macd_h[idx_1], x2=bar_index[idx_2], y2=macd_h[idx_2], color=color.red, width=1)
    label.new(bar_index[idx_2 - (idx_2 - idx_1)/2], math.max(macd_h[idx_1], macd_h[idx_2]) - (math.max(macd_h[idx_1], macd_h[idx_2]) - math.min(macd_h[idx_1], macd_h[idx_2])) / 2, color=color.red, style=label.style_label_down, text="Hidden bearish", size=size.small)
    
if divergence == 'classic'
    line.new(x1=bar_index[idx_1], y1=macd_h[idx_1], x2=bar_index[idx_2], y2=macd_h[idx_2], color=color.green, width=1)
    label.new(bar_index[idx_2 - (idx_2 - idx_1)/2], math.max(macd_h[idx_1], macd_h[idx_2]) - (math.max(macd_h[idx_1], macd_h[idx_2]) - math.min(macd_h[idx_1], macd_h[idx_2])) / 2, color=color.green, style=label.style_label_down, text="Classic bearish", size=size.small)
    
alertcondition(barstate.islast and (macd_h >= 0 and macd_h[1] < 0) and a_divergence == 'classic', title='Classic bullish', message='Classic bullish MACD divergence')
alertcondition(barstate.islast and (macd_h >= 0 and macd_h[1] < 0) and a_divergence == 'hidden', title='Hidden bullish', message='Hidden bullish MACD divergence')
alertcondition(barstate.islast and (macd_h <= 0 and macd_h[1] > 0) and divergence == 'classic', title='Classic bearish', message='Classic bearish MACD divergence')
alertcondition(barstate.islast and (macd_h <= 0 and macd_h[1] > 0) and divergence == 'hidden', title='Hidden bearish', message='Hidden bearish MACD divergence')
alertcondition(barstate.islast and ((macd_h >= 0 and macd_h[1] < 0) or (macd_h <= 0 and macd_h[1] > 0)) and (a_divergence == 'classic' or a_divergence == 'hidden' or divergence == 'classic' or divergence == 'hidden'), title='Any divergence', message='MACD divergence')