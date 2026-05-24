from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from app.prusa import PrusaLinkClient
from app.state import SharedState
import uvicorn
import time
import os
import glob

app = FastAPI()
# Serve debug images from web/static
app.mount("/static", StaticFiles(directory="web/static"), name="static")

prusa = PrusaLinkClient()
state_manager = SharedState()

@app.get("/api/status")
async def get_status():
    data = state_manager.load()
    return data

@app.post("/api/control/{command}")
async def control_printer(command: str):
    if command == "pause":
        success = prusa.pause_print()
    elif command == "resume":
        success = prusa.resume_print()
    elif command == "stop":
        success = prusa.stop_print()
    else:
        return JSONResponse({"error": "Invalid command"}, status_code=400)
    return {"success": success}

@app.get("/", response_class=HTMLResponse)
async def get_dashboard(request: Request):
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>MTP AI Quality Dashboard</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <script src="https://cdn.jsdelivr.net/npm/apexcharts"></script>
        <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Inter:wght@300;400;600&display=swap" rel="stylesheet">
        <style>
            body { background-color: #050505; color: #e2e8f0; font-family: 'Inter', sans-serif; overflow-x: hidden; }
            .cyber-panel { background: rgba(15, 23, 42, 0.6); backdrop-filter: blur(12px); border: 1px solid rgba(255,255,255,0.05); border-radius: 16px; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }
            .neon-text { text-shadow: 0 0 10px rgba(16, 185, 129, 0.5); }
            .neon-border-green { border: 1px solid rgba(16, 185, 129, 0.3); box-shadow: 0 0 20px rgba(16, 185, 129, 0.1); }
            .neon-border-red { border: 1px solid rgba(239, 68, 68, 0.5); box-shadow: 0 0 30px rgba(239, 68, 68, 0.2); }
            .font-mono { font-family: 'Orbitron', sans-serif; }
            .stat-card { transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1); }
            .stat-card:hover { transform: translateY(-4px); border-color: rgba(255,255,255,0.2); background: rgba(30, 41, 59, 0.4); }
            .progress-glow { box-shadow: 0 0 15px rgba(59, 130, 246, 0.5); }
            .ai-view { object-fit: cover; filter: brightness(1.2) contrast(1.1) sepia(0.2) hue-rotate(100deg); }
        </style>
    </head>
    <body class="p-6 md:p-10">
        <div class="max-w-[1600px] mx-auto">
            <!-- Header -->
            <header class="flex flex-col md:flex-row justify-between items-start md:items-center mb-10 gap-6">
                <div>
                    <h1 class="text-5xl font-bold font-mono text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-cyan-500 tracking-tighter">MTP PIPELINE <span class="text-sm font-light text-slate-500 align-top ml-2">V2.0 HYBRID</span></h1>
                    <p class="text-slate-500 text-xs uppercase tracking-[0.3em] mt-2 flex items-center">
                        <span class="inline-block w-2 h-2 bg-emerald-500 rounded-full mr-2 animate-pulse"></span> 
                        Autonomous Quality Enforcement Active
                    </p>
                </div>
                <div class="flex items-center gap-4 bg-slate-900/50 p-2 rounded-2xl border border-white/5">
                    <button onclick="control('resume')" class="hover:bg-emerald-500/20 text-emerald-400 px-6 py-3 rounded-xl font-bold transition-all text-sm tracking-widest">RESUME</button>
                    <button onclick="control('pause')" class="hover:bg-amber-500/20 text-amber-400 px-6 py-3 rounded-xl font-bold transition-all text-sm tracking-widest">PAUSE</button>
                    <button onclick="control('stop')" class="bg-red-500/10 hover:bg-red-500/20 text-red-500 px-6 py-3 rounded-xl font-bold transition-all text-sm tracking-widest">EMERGENCY STOP</button>
                </div>
            </header>

            <div class="grid grid-cols-12 gap-8">
                <!-- Left: AI Perspective & Main Feed -->
                <div class="col-span-12 xl:col-span-8 flex flex-col gap-8">
                    <div class="grid grid-cols-2 gap-6">
                        <div class="cyber-panel p-1 relative group overflow-hidden aspect-video">
                            <div class="absolute top-4 left-4 z-20 bg-black/60 backdrop-blur px-3 py-1 rounded-full text-[10px] font-bold tracking-widest border border-white/10 uppercase">Live Print Feed</div>
                            <div class="w-full h-full bg-slate-900 flex items-center justify-center italic text-slate-600">RTSP Stream (Main View)</div>
                        </div>
                        <div class="cyber-panel p-1 relative group overflow-hidden aspect-video neon-border-green" id="ai-container">
                            <div class="absolute top-4 left-4 z-20 bg-emerald-500/80 backdrop-blur px-3 py-1 rounded-full text-[10px] font-bold tracking-widest text-black uppercase">AI Perspective (ROI)</div>
                            <img id="debug-img" src="/static/debug_view.jpg" class="w-full h-full ai-view rounded-xl" onerror="this.style.display='none'">
                            <div id="alert-overlay" class="hidden absolute inset-0 bg-red-600/30 backdrop-blur-sm flex items-center justify-center z-10">
                                <span class="text-white font-mono text-2xl font-bold tracking-tighter animate-bounce">DEFECT DETECTED</span>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Analytics -->
                    <div class="grid grid-cols-2 gap-8">
                        <div class="cyber-panel p-6 h-[300px]">
                            <h3 class="text-xs font-bold text-slate-500 uppercase tracking-widest mb-4">Thermal Stability (Nozzle vs Bed)</h3>
                            <div id="tempChart" class="h-full"></div>
                        </div>
                        <div class="cyber-panel p-6 h-[300px]">
                            <h3 class="text-xs font-bold text-slate-500 uppercase tracking-widest mb-4">Hybrid Similarity Score (Confidence)</h3>
                            <div id="scoreChart" class="h-full"></div>
                        </div>
                    </div>
                </div>

                <!-- Right: Metrics & Controls -->
                <div class="col-span-12 xl:col-span-4 flex flex-col gap-6">
                    <!-- Status Header -->
                    <div id="status-card" class="cyber-panel p-8 neon-border-green transition-all duration-500">
                        <div class="flex justify-between items-center mb-2">
                            <span class="text-xs text-slate-400 uppercase font-bold tracking-tighter">System State</span>
                            <span id="update-ts" class="text-[9px] text-slate-600 font-mono tracking-tighter">UPDATED JUST NOW</span>
                        </div>
                        <div id="state" class="text-5xl font-mono text-emerald-400 tracking-tighter">ACTIVE</div>
                    </div>

                    <!-- AI Metrics -->
                    <div class="cyber-panel p-6 space-y-6">
                        <div>
                            <div class="flex justify-between items-end mb-2">
                                <span class="text-xs text-slate-400 font-bold uppercase tracking-widest">Ideal Similarity</span>
                                <span id="score-text" class="text-2xl font-mono text-emerald-400">100%</span>
                            </div>
                            <div class="w-full bg-white/5 h-1.5 rounded-full overflow-hidden">
                                <div id="score-bar" class="bg-gradient-to-r from-emerald-600 to-emerald-400 h-full transition-all duration-500" style="width: 100%"></div>
                            </div>
                        </div>

                        <div class="space-y-2">
                            <div class="flex justify-between items-end mb-1">
                                <span class="text-[10px] text-slate-400 font-bold uppercase tracking-widest">Defect Streak (Response at <span id="max-limit-text">15</span>)</span>
                                <span id="streak-text" class="text-lg font-mono text-slate-300">0/15</span>
                            </div>
                            <div class="w-full bg-white/5 h-2 rounded-full overflow-hidden flex gap-1">
                                <!-- Dynamic blocks for the streak -->
                                <div id="streak-container" class="flex w-full h-full gap-0.5"></div>
                            </div>
                        </div>

                        <div class="grid grid-cols-2 gap-6 pt-2 border-t border-white/5">
                            <div>
                                <div class="text-[10px] text-slate-500 uppercase font-bold mb-1">Defect Match</div>
                                <div id="defect-match-text" class="text-lg font-mono text-slate-300">0.000</div>
                            </div>
                            <div>
                                <div class="text-[10px] text-slate-500 uppercase font-bold mb-1">AI Prob</div>
                                <div id="defect-prob-text" class="text-lg font-mono text-slate-300">0.0%</div>
                            </div>
                        </div>
                    </div>

                    <!-- Printer Stats -->
                    <div class="grid grid-cols-2 gap-4">
                        <div class="cyber-panel p-5 stat-card">
                            <div class="text-[10px] text-slate-500 uppercase font-bold mb-1">Nozzle</div>
                            <div class="text-2xl font-mono text-white tracking-tighter"><span id="nozzle-temp">--</span>°</div>
                        </div>
                        <div class="cyber-panel p-5 stat-card">
                            <div class="text-[10px] text-slate-500 uppercase font-bold mb-1">Bed</div>
                            <div class="text-2xl font-mono text-white tracking-tighter"><span id="bed-temp">--</span>°</div>
                        </div>
                        <div class="cyber-panel p-5 stat-card border-l-2 border-l-blue-500">
                            <div class="text-[10px] text-slate-500 uppercase font-bold mb-1">Z-Height</div>
                            <div class="text-2xl font-mono text-white tracking-tighter"><span id="z-height">--</span><span class="text-xs text-slate-600 ml-1">mm</span></div>
                        </div>
                        <div class="cyber-panel p-5 stat-card border-l-2 border-l-amber-500">
                            <div class="text-[10px] text-slate-500 uppercase font-bold mb-1">Speed</div>
                            <div class="text-2xl font-mono text-white tracking-tighter"><span id="speed">--</span><span class="text-xs text-slate-600 ml-1">%</span></div>
                        </div>
                    </div>

                    <!-- Progress -->
                    <div class="cyber-panel p-6 bg-blue-500/5 border-blue-500/10">
                        <div class="flex justify-between items-end mb-3">
                            <span class="text-xs text-blue-400 font-bold uppercase tracking-widest">Progress</span>
                            <span id="remaining-text" class="text-xs text-slate-500 font-mono tracking-tighter">--:--:--</span>
                        </div>
                        <div class="w-full bg-black/40 h-3 rounded-full overflow-hidden border border-white/5">
                            <div id="progress-bar" class="bg-gradient-to-r from-blue-600 to-blue-400 h-full transition-all duration-1000 progress-glow" style="width: 0%"></div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <script>
            let tempData = [];
            let scoreData = [];
            
            const tempChart = new ApexCharts(document.querySelector("#tempChart"), {
                series: [{ name: 'Nozzle', data: [] }, { name: 'Bed', data: [] }],
                chart: { type: 'line', height: '100%', animations: { enabled: false }, toolbar: { show: false }, background: 'transparent' },
                stroke: { curve: 'smooth', width: 3 },
                colors: ['#10b981', '#3b82f6'],
                grid: { borderColor: 'rgba(255,255,255,0.05)' },
                theme: { mode: 'dark' },
                xaxis: { labels: { show: false } },
                yaxis: { labels: { style: { colors: '#64748b' } } }
            });
            tempChart.render();

            const scoreChart = new ApexCharts(document.querySelector("#scoreChart"), {
                series: [{ name: 'Confidence', data: [] }],
                chart: { type: 'area', height: '100%', animations: { enabled: false }, toolbar: { show: false }, background: 'transparent' },
                fill: { type: 'gradient', gradient: { shadeIntensity: 1, opacityFrom: 0.4, opacityTo: 0.05 } },
                stroke: { curve: 'stepline', width: 2 },
                colors: ['#8b5cf6'],
                grid: { borderColor: 'rgba(255,255,255,0.05)' },
                theme: { mode: 'dark' },
                xaxis: { labels: { show: false } },
                yaxis: { min: 0, max: 1, labels: { style: { colors: '#64748b' } } }
            });
            scoreChart.render();

            async function control(cmd) {
                await fetch(`/api/control/${cmd}`, { method: 'POST' });
            }

            async function refresh() {
                try {
                    const res = await fetch('/api/status');
                    const data = await res.json();
                    
                    document.getElementById('state').innerText = data.state || 'IDLE';
                    document.getElementById('nozzle-temp').innerText = Math.round(data.nozzle_temp || 0);
                    document.getElementById('bed-temp').innerText = Math.round(data.bed_temp || 0);
                    document.getElementById('z-height').innerText = (data.z_height || 0).toFixed(2);
                    document.getElementById('speed').innerText = Math.round(data.speed || 100);
                    
                    document.getElementById('score-text').innerText = ((data.score || 0) * 100).toFixed(1) + '%';
                    document.getElementById('score-bar').style.width = ((data.score || 0) * 100) + '%';
                    
                    document.getElementById('defect-match-text').innerText = (data.defect_match || 0).toFixed(3);
                    document.getElementById('defect-prob-text').innerText = ((data.defect_prob || 0) * 100).toFixed(1) + '%';
                    
                    // Update Streak Logic
                    const count = data.defect_count || 0;
                    const limit = data.max_defect_limit || 15;
                    document.getElementById('max-limit-text').innerText = limit;
                    document.getElementById('streak-text').innerText = `${count}/${limit}`;
                    
                    const streakContainer = document.getElementById('streak-container');
                    streakContainer.innerHTML = '';
                    for (let i = 0; i < limit; i++) {
                        const block = document.createElement('div');
                        block.className = `flex-1 h-full rounded-sm transition-all duration-300 ${i < count ? 'bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.5)]' : 'bg-white/5'}`;
                        streakContainer.appendChild(block);
                    }

                    const progress = data.progress || 0;
                    document.getElementById('progress-bar').style.width = progress + '%';

                    // Update Image with cache bust
                    const img = document.getElementById('debug-img');
                    img.src = '/static/debug_view.jpg?t=' + Date.now();
                    img.style.display = 'block';

                    if (data.alert) {
                        document.getElementById('alert-overlay').classList.remove('hidden');
                        document.getElementById('status-card').classList.add('neon-border-red');
                        document.getElementById('status-card').classList.remove('neon-border-green');
                        document.getElementById('state').classList.add('text-red-500');
                    } else {
                        document.getElementById('alert-overlay').classList.add('hidden');
                        document.getElementById('status-card').classList.add('neon-border-green');
                        document.getElementById('status-card').classList.remove('neon-border-red');
                        document.getElementById('state').classList.remove('text-red-500');
                    }

                    // Update Charts
                    tempData.push({ x: Date.now(), y1: data.nozzle_temp, y2: data.bed_temp });
                    scoreData.push({ x: Date.now(), y: data.score });
                    if (tempData.length > 30) tempData.shift();
                    if (scoreData.length > 30) scoreData.shift();

                    tempChart.updateSeries([{ data: tempData.map(d => d.y1) }, { data: tempData.map(d => d.y2) }]);
                    scoreChart.updateSeries([{ data: scoreData.map(d => d.y) }]);

                } catch (e) {}
            }

            setInterval(refresh, 2000);
        </script>
    </body>
    </html>
    """
    return html_content

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
