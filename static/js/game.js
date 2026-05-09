/**
 * 三国志策略游戏 - 前端逻辑
 */
const API = '/api';
let selectedFactionId = null;
let gameState = null;
let mapData = null;
let mapScale = 1;
let mapOffsetX = 0, mapOffsetY = 0;
let isDragging = false, dragStartX = 0, dragStartY = 0;

// ===== 认证相关 =====
// Token通过HttpOnly Cookie管理，无需JS存储
let currentUser = null;

// ===== 工具函数 =====
async function api(path, method = 'GET', body = null) {
    const opts = { 
        method, 
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include'  // 发送Cookie
    };
    
    if (body) opts.body = JSON.stringify(body);
    
    try {
        const res = await fetch(API + path, opts);
        
        // 处理401错误 - 重定向到登录页
        if (res.status === 401) {
            window.location.href = '/login';
            return { success: false, error: 'Unauthorized' };
        }
        
        return res.json();
    } catch (e) {
        console.error('API Error:', e);
        return { success: false, error: e.message };
    }
}

// 退出登录
async function logout() {
    try {
        await fetch(API + '/auth/logout', { 
            method: 'POST',
            credentials: 'include'
        });
    } catch (e) {}
    window.location.href = '/login';
}

// 显示用户信息
function showUserInfo() {
    const userEl = document.getElementById('hud-user');
    if (userEl && currentUser) {
        userEl.textContent = currentUser;
    }
}

function $(sel) { return document.querySelector(sel); }
function $$(sel) { return document.querySelectorAll(sel); }

function showToast(msg, type = 'info') {
    const t = document.createElement('div');
    t.className = `toast ${type}`;
    t.textContent = msg;
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 3000);
}

function formatNum(n) {
    if (n >= 10000) return (n / 10000).toFixed(1) + '万';
    return n.toLocaleString();
}

// ===== 开始界面 =====
async function initStartScreen() {
    const factions = await api('/factions');
    // 如果游戏未开始，先创建一个临时游戏来获取势力列表
    if (!factions || factions.length === 0) {
        await api('/game/new', 'POST', { faction_id: 1 });
        return initStartScreen();
    }
    const grid = $('#faction-grid');
    grid.innerHTML = '';
    factions.forEach(f => {
        const card = document.createElement('div');
        card.className = 'faction-card';
        card.dataset.id = f.id;
        card.innerHTML = `
            <div class="fname" style="color:${f.color}">${f.name}</div>
            <div class="fleader">君主：${f.leader}</div>
        `;
        card.onclick = () => {
            $$('.faction-card').forEach(c => c.classList.remove('selected'));
            card.classList.add('selected');
            selectedFactionId = f.id;
            $('#btn-start').disabled = false;
        };
        grid.appendChild(card);
    });
}

$('#btn-start').onclick = async () => {
    if (!selectedFactionId) return;
    const res = await api('/game/new', 'POST', { faction_id: selectedFactionId });
    if (res.success) {
        $('#start-screen').classList.remove('active');
        $('#game-screen').classList.add('active');
        await loadGameState();
        initMap();
    }
};

// ===== 游戏状态 =====
async function loadGameState() {
    gameState = await api('/game/state');
    if (!gameState.running) return;
    updateHUD();
    await loadCityList();
    await loadGeneralList();
    await loadFactionList();
    updateLogs();
}

function updateHUD() {
    if (!gameState) return;
    $('#hud-year').textContent = gameState.year + '年';
    $('#hud-season').textContent = gameState.season;
    $('#hud-turn').textContent = gameState.turn;
    if (gameState.player_faction) {
        $('#hud-faction').textContent = gameState.player_faction.name;
        $('#hud-faction').style.background = gameState.player_faction.color;
    }
    const r = gameState.resources;
    $('#res-food').textContent = formatNum(r.food);
    $('#res-gold').textContent = formatNum(r.gold);
    $('#res-pop').textContent = formatNum(r.population);
    $('#res-troops').textContent = formatNum(r.troops);
}

function updateLogs() {
    const list = $('#log-list');
    list.innerHTML = '';
    (gameState.logs || []).slice().reverse().forEach(log => {
        const div = document.createElement('div');
        div.className = 'log-entry';
        div.textContent = log;
        list.appendChild(div);
    });
}

// ===== 结束回合 =====
$('#btn-end-turn').onclick = async () => {
    const res = await api('/game/end_turn', 'POST');
    if (res.success) {
        showToast(`${res.year}年${res.season}季 - 第${res.turn}回合`, 'info');
        await loadGameState();
        await loadMapData();
        drawMap();
    }
};

// ===== 编辑模式切换 =====
(function() {
    var editBtn = document.getElementById('btn-edit-mode');
    console.log('查找编辑按钮:', editBtn);
    if (editBtn) {
        editBtn.onclick = function() {
            console.log('编辑按钮被点击');
            toggleEditMode();
        };
        console.log('编辑按钮事件已绑定');
    } else {
        console.error('未找到编辑按钮元素!');
    }
})();

// ===== 标签页切换 =====
$$('.tab').forEach(tab => {
    tab.onclick = () => {
        $$('.tab').forEach(t => t.classList.remove('active'));
        $$('.tab-content').forEach(c => c.classList.remove('active'));
        tab.classList.add('active');
        $(`#${tab.dataset.tab}`).classList.add('active');
    };
});

// ===== 城池列表 =====
async function loadCityList() {
    const cities = await api('/cities');
    const list = $('#city-list');
    list.innerHTML = '';
    // 先显示己方城池
    const sorted = cities.sort((a, b) => {
        const aM = a.faction_id === selectedFactionId ? 0 : 1;
        const bM = b.faction_id === selectedFactionId ? 0 : 1;
        return aM - bM;
    });
    sorted.forEach(c => {
        const isMine = c.faction_id === selectedFactionId;
        const card = document.createElement('div');
        card.className = `city-card${isMine ? ' mine' : ''}`;
        card.innerHTML = `
            <div class="city-header">
                <span class="city-name">${c.is_capital ? '★ ' : ''}${c.name}</span>
                <span class="city-faction" style="background:${c.faction_color}">${c.faction_name}</span>
            </div>
            <div class="city-stats">
                <span>👥${formatNum(c.population)}</span>
                <span>⚔️${formatNum(c.troop_count)}</span>
                <span>🛡️${c.defense}</span>
                <span>🌾${formatNum(c.food_storage)}</span>
                <span>💰${formatNum(c.gold_storage)}</span>
                <span>🏠${c.general_count}将</span>
            </div>
        `;
        card.onclick = () => showCityDetail(c.id);
        list.appendChild(card);
    });
}

// ===== 武将列表 =====
async function loadGeneralList() {
    const generals = await api(`/generals?faction_id=${selectedFactionId}`);
    const list = $('#general-list');
    list.innerHTML = '';
    generals.sort((a, b) => b.overall_rating - a.overall_rating).forEach(g => {
        const card = document.createElement('div');
        card.className = 'general-card';
        const avatarSrc = g.avatar ? `/static/portraits/${g.avatar}` : '';
        card.innerHTML = `
            <img class="avatar" src="${avatarSrc}" alt="${g.name}" onerror="this.style.display='none'">
            <div class="gen-info">
                <div class="gen-name">${g.is_leader ? '👑 ' : ''}${g.name}${g.nickname ? ' (' + g.nickname + ')' : ''}</div>
                <div class="gen-sub">${g.city_name} · ${g.is_idle ? '空闲' : '忙碌'}</div>
                <div class="gen-stats">
                    <span class="stat stat-force">武${g.force}</span>
                    <span class="stat stat-int">智${g.intelligence}</span>
                    <span class="stat stat-lead">统${g.leadership}</span>
                    <span class="stat stat-pol">政${g.politics}</span>
                    <span class="stat stat-charm">魅${g.charm}</span>
                </div>
            </div>
        `;
        card.onclick = () => showGeneralDetail(g.id);
        list.appendChild(card);
    });
}

// ===== 势力列表 =====
async function loadFactionList() {
    const factions = await api('/factions');
    const list = $('#faction-list');
    list.innerHTML = '';
    factions.sort((a, b) => b.power - a.power).forEach(f => {
        const item = document.createElement('div');
        item.className = 'faction-item';
        item.innerHTML = `
            <div class="fi-header">
                <span class="fi-name" style="color:${f.color}">${f.name}</span>
                <span style="font-size:12px;color:var(--text2)">${f.type === 'player' ? '👤 玩家' : '🤖 AI'}</span>
            </div>
            <div class="fi-stats">
                <span>君主：${f.leader}</span>
                <span>实力：${formatNum(f.power)}</span>
                <span>城池：${f.city_count}</span>
                <span>武将：${f.general_count}</span>
            </div>
        `;
        list.appendChild(item);
    });
}

// ===== 城池详情弹窗 =====
async function showCityDetail(cityId) {
    const city = await api(`/cities/${cityId}`);
    const isMine = city.faction_id === selectedFactionId;
    let html = `<div class="city-detail">
        <div class="cd-header">
            <h2>${city.is_capital ? '★ ' : ''}${city.name}</h2>
            <span class="city-faction" style="background:${city.faction_color};padding:4px 10px;border-radius:4px">${city.faction_name}</span>
        </div>
        <div class="cd-stats">
            <div class="cd-stat"><div class="cd-val">${formatNum(city.population)}</div><div class="cd-label">人口</div></div>
            <div class="cd-stat"><div class="cd-val">${formatNum(city.troop_count)}</div><div class="cd-label">驻军</div></div>
            <div class="cd-stat"><div class="cd-val">${city.defense}</div><div class="cd-label">城防</div></div>
            <div class="cd-stat"><div class="cd-val">Lv.${city.wall_level}</div><div class="cd-label">城墙</div></div>
            <div class="cd-stat"><div class="cd-val">${formatNum(city.food_storage)}</div><div class="cd-label">粮草</div></div>
            <div class="cd-stat"><div class="cd-val">${formatNum(city.gold_storage)}</div><div class="cd-label">金钱</div></div>
            <div class="cd-stat"><div class="cd-val">+${city.food_production}</div><div class="cd-label">粮食产出</div></div>
            <div class="cd-stat"><div class="cd-val">+${city.gold_production}</div><div class="cd-label">金钱产出</div></div>
            <div class="cd-stat"><div class="cd-val">${city.general_count}</div><div class="cd-label">武将</div></div>
        </div>
        <div class="cd-generals">
            <h3>驻守武将</h3>
            <div class="cd-gen-list">
                ${city.generals.map(g => `
                    <div class="cd-gen-chip" onclick="showGeneralDetail(${g.id})">
                        <img src="/static/portraits/${g.avatar}" onerror="this.style.display='none'" width="24" height="24">
                        ${g.name}
                    </div>
                `).join('')}
                ${city.generals.length === 0 ? '<span style="color:var(--text2)">无武将驻守</span>' : ''}
            </div>
        </div>`;

    if (isMine) {
        html += `<div style="margin-top:16px;display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-sm" onclick="showActionPanel('develop',${cityId})">📈 开发</button>
            <button class="btn btn-sm" onclick="showActionPanel('educate',${cityId})">📚 教育</button>
            <button class="btn btn-sm" onclick="showActionPanel('transport',${cityId})">🚚 运输</button>
            <button class="btn btn-sm" onclick="showActionPanel('transfer',${cityId})">🔄 调动</button>
            <button class="btn btn-sm" onclick="showActionPanel('conscript',${cityId})">🏹 征兵</button>
            <button class="btn btn-sm" onclick="showActionPanel('fortify',${cityId})">🏰 修城</button>
            <button class="btn btn-sm" onclick="showActionPanel('train',${cityId})">⚔️ 训练</button>
            <button class="btn btn-sm" onclick="showActionPanel('scout',${cityId})">🔍 探索</button>
        </div>`;
    }
    html += '</div>';
    showModal(city.name, html);
}

// ===== 武将详情弹窗 =====
async function showGeneralDetail(genId) {
    const g = await api(`/generals/${genId}`);
    const avatarSrc = g.avatar ? `/static/portraits/${g.avatar}` : '';
    const barColor = (val) => {
        if (val >= 90) return '#ff4444';
        if (val >= 75) return '#ff8800';
        if (val >= 60) return '#ffcc00';
        return '#66bb6a';
    };
    const attrBar = (label, val, color) => `
        <div class="attr-row">
            <span class="attr-label">${label}</span>
            <span class="attr-value" style="color:${color}">${val}</span>
        </div>
        <div class="attr-bar"><div class="fill" style="width:${val}%;background:${color}"></div></div>
    `;
    const html = `<div class="gen-detail">
        <div class="gen-portrait">
            <img src="${avatarSrc}" alt="${g.name}" onerror="this.src=''" style="width:100px;height:100px;border-radius:8px;object-fit:cover;border:2px solid var(--gold)">
            <div style="margin-top:8px;font-size:13px;color:var(--text2)">综合评分</div>
            <div style="font-size:24px;font-weight:bold;color:var(--gold)">${g.overall_rating}</div>
        </div>
        <div class="gen-attrs">
            <h2>${g.is_leader ? '👑 ' : ''}${g.name}${g.nickname ? ' · ' + g.nickname : ''}</h2>
            <div style="font-size:13px;color:var(--text2);margin-bottom:10px">
                ${g.faction_name} · ${g.city_name} · ${g.gender} · ${g.age}岁 · Lv.${g.level}
                ${g.is_idle ? ' · <span style="color:var(--green)">空闲</span>' : ' · <span style="color:var(--red)">忙碌</span>'}
            </div>
            <div class="attr-grid">
                ${attrBar('武力', g.force, '#ff6b6b')}
                ${attrBar('智力', g.intelligence, '#69b4ff')}
                ${attrBar('统率', g.leadership, '#ffd93d')}
                ${attrBar('政治', g.politics, '#6bcb77')}
                ${attrBar('魅力', g.charm, '#ee82ee')}
            </div>
            <div style="margin-top:8px">
                <div class="attr-row"><span class="attr-label">忠诚</span><span class="attr-value">${g.loyalty}</span></div>
                <div class="attr-row"><span class="attr-label">经验</span><span class="attr-value">${g.experience}</span></div>
            </div>
        </div>
    </div>`;
    showModal(g.name, html);
}

// ===== 弹窗控制 =====
function showModal(title, bodyHtml) {
    $('#modal-title').textContent = title;
    $('#modal-body').innerHTML = bodyHtml;
    $('#modal-overlay').style.display = 'flex';
}

function closeModal() {
    $('#modal-overlay').style.display = 'none';
}

$('#btn-close-modal').onclick = closeModal;
$('#modal-overlay').onclick = (e) => {
    if (e.target === $('#modal-overlay')) closeModal();
};

// ===== 操作面板 =====
async function showActionPanel(action, cityId) {
    closeModal();
    const panel = $('#action-panel');
    const body = $('#action-body');
    const title = $('#action-title');
    panel.style.display = 'block';

    // 获取城池武将
    const generals = await api(`/generals?city_id=${cityId}&faction_id=${selectedFactionId}`);
    const idleGens = generals.filter(g => g.is_idle);
    const genOptions = idleGens.map(g => `<option value="${g.id}">${g.name}（武${g.force} 智${g.intelligence} 统${g.leadership} 政${g.politics}）</option>`).join('');

    if (!genOptions) {
        body.innerHTML = '<p style="color:var(--red)">该城池没有空闲武将可执行此操作</p>';
        title.textContent = '无可用武将';
        return;
    }

    const actionMap = {
        develop: { label: '📈 开发内政', desc: '消耗100金，提升粮食/金钱产出（受政治影响）' },
        educate: { label: '📚 推行教育', desc: '消耗80金，提升人口（受智力影响）' },
        scout: { label: '🔍 探索武将', desc: '消耗50金，搜寻在野人才（受魅力/智力影响）' },
        conscript: { label: '🏹 征兵', desc: '每兵5金，从人口中征召士兵（受统率影响）' },
        fortify: { label: '🏰 修城', desc: '消耗150金+500粮，提升城防（受政治影响）' },
        train: { label: '⚔️ 训练', desc: '消耗100金+300粮，训练驻军（受武力/统率影响）' },
        transport: { label: '🚚 运输资源', desc: '在己方城池间转运粮草/金钱（受统率影响损耗）' },
        transfer: { label: '🔄 调动武将', desc: '将武将调往另一座己方城池' },
    };

    const info = actionMap[action] || { label: action, desc: '' };
    title.textContent = info.label;

    let formHtml = `<p style="font-size:12px;color:var(--text2);margin-bottom:10px">${info.desc}</p>`;
    formHtml += `<div class="action-row"><label>武将</label><select id="act-general">${genOptions}</select></div>`;

    if (action === 'conscript') {
        const allGens = generals.map(g => `<option value="${g.id}">${g.name}</option>`).join('');
        formHtml += `<div class="action-row"><label>数量</label><input id="act-amount" type="number" value="500" min="1" max="10000"></div>`;
        formHtml += `<div class="action-row"><label>分配给</label><select id="act-target"><option value="0">城池驻军</option>${allGens}</select></div>`;
    }
    if (action === 'transport') {
        const myCities = await api(`/cities`);
        const otherCities = myCities.filter(c => c.faction_id === selectedFactionId && c.id !== cityId);
        const cityOpts = otherCities.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
        formHtml += `<div class="action-row"><label>目标城池</label><select id="act-target-city">${cityOpts}</select></div>`;
        formHtml += `<div class="action-row"><label>资源类型</label><select id="act-res-type"><option value="food">粮草</option><option value="gold">金钱</option></select></div>`;
        formHtml += `<div class="action-row"><label>数量</label><input id="act-amount" type="number" value="1000" min="1"></div>`;
    }
    if (action === 'transfer') {
        const myCities = await api(`/cities`);
        const otherCities = myCities.filter(c => c.faction_id === selectedFactionId && c.id !== cityId);
        const cityOpts = otherCities.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
        formHtml += `<div class="action-row"><label>目标城池</label><select id="act-target-city">${cityOpts}</select></div>`;
    }

    formHtml += `<div class="action-buttons"><button class="btn btn-primary" id="btn-exec-action">执行</button></div>`;
    body.innerHTML = formHtml;

    $('#btn-exec-action').onclick = () => executeAction(action, cityId);
}

async function executeAction(action, cityId) {
    const genId = parseInt($('#act-general')?.value);
    let res;
    switch (action) {
        case 'develop':
            res = await api('/domestic/develop', 'POST', { city_id: cityId, general_id: genId });
            break;
        case 'educate':
            res = await api('/domestic/educate', 'POST', { city_id: cityId, general_id: genId });
            break;
        case 'scout':
            res = await api('/military/scout', 'POST', { city_id: cityId, general_id: genId });
            break;
        case 'conscript': {
            const amount = parseInt($('#act-amount')?.value || 500);
            const targetId = parseInt($('#act-target')?.value || 0);
            res = await api('/military/conscript', 'POST', { city_id: cityId, general_id: genId, amount, target_general_id: targetId });
            break;
        }
        case 'fortify':
            res = await api('/military/fortify', 'POST', { city_id: cityId, general_id: genId });
            break;
        case 'train':
            res = await api('/military/train', 'POST', { city_id: cityId, general_id: genId });
            break;
        case 'transport': {
            const targetCityId = parseInt($('#act-target-city')?.value);
            const resType = $('#act-res-type')?.value;
            const amount = parseInt($('#act-amount')?.value || 1000);
            res = await api('/domestic/transport', 'POST', {
                source_city_id: cityId, target_city_id: targetCityId,
                general_id: genId, resource_type: resType, amount
            });
            break;
        }
        case 'transfer': {
            const targetCityId = parseInt($('#act-target-city')?.value);
            res = await api('/domestic/transfer', 'POST', {
                source_city_id: cityId, target_city_id: targetCityId, general_id: genId
            });
            break;
        }
    }
    if (res) {
        showToast(res.message, res.success ? 'success' : 'error');
        closeActionPanel();
        await loadGameState();
        await loadMapData();
        drawMap();
    }
}

function closeActionPanel() {
    $('#action-panel').style.display = 'none';
}
$('#btn-close-action').onclick = closeActionPanel;

// ===== 地图系统 =====
const MAP_W = 50, MAP_H = 50;
const CELL = 10; // 基础单元格大小
let mapBackgroundImg = null;

// ===== 编辑模式 =====
let editMode = false;
let selectedCityForEdit = null;
let isDraggingCity = false;
let dragCityStartX = 0, dragCityStartY = 0;
let originalCityPos = { x: 0, y: 0 };

function loadMapBackground() {
    return new Promise((resolve) => {
        const img = new Image();
        img.onload = () => { mapBackgroundImg = img; resolve(); };
        img.onerror = () => { resolve(); };
        img.src = '/resources/map_background.png';
    });
}

async function loadMapData() {
    mapData = await api('/map/data');
}

function initMap() {
    loadMapBackground().then(() => {
        loadMapData().then(() => {
            resizeCanvas();
            drawMap();
        });
    });
    const canvas = $('#game-map');
    
    // 拖拽地图
    canvas.addEventListener('mousedown', e => {
        const rect = canvas.getBoundingClientRect();
        const mx = (e.clientX - rect.left - mapOffsetX) / mapScale;
        const my = (e.clientY - rect.top - mapOffsetY) / mapScale;
        
        // 编辑模式：检查是否点击了城池
        if (editMode && mapData) {
            for (const city of mapData.cities) {
                const cx = city.x * CELL + CELL / 2;
                const cy = city.y * CELL + CELL / 2;
                if (Math.abs(mx - cx) < CELL && Math.abs(my - cy) < CELL) {
                    // 选中并开始拖动城池
                    selectedCityForEdit = city;
                    isDraggingCity = true;
                    dragCityStartX = mx;
                    dragCityStartY = my;
                    originalCityPos = { x: city.x, y: city.y };
                    showEditPanel(city);
                    return;
                }
            }
        }
        
        // 正常地图拖拽
        isDragging = true;
        dragStartX = e.clientX - mapOffsetX;
        dragStartY = e.clientY - mapOffsetY;
    });
    
    canvas.addEventListener('mousemove', e => {
        const rect = canvas.getBoundingClientRect();
        const mx = (e.clientX - rect.left - mapOffsetX) / mapScale;
        const my = (e.clientY - rect.top - mapOffsetY) / mapScale;
        
        // 编辑模式：拖动城池
        if (editMode && isDraggingCity && selectedCityForEdit) {
            const newX = Math.round(mx / CELL);
            const newY = Math.round(my / CELL);
            // 限制范围
            selectedCityForEdit.x = Math.max(0, Math.min(MAP_W, newX));
            selectedCityForEdit.y = Math.max(-5, Math.min(MAP_H, newY));
            // 更新编辑面板
            $('#edit-city-x').value = selectedCityForEdit.x;
            $('#edit-city-y').value = selectedCityForEdit.y;
            drawMap();
            return;
        }
        
        // 正常地图拖拽
        if (isDragging) {
            mapOffsetX = e.clientX - dragStartX;
            mapOffsetY = e.clientY - dragStartY;
            drawMap();
        }
    });
    
    canvas.addEventListener('mouseup', () => {
        if (isDraggingCity && selectedCityForEdit) {
            isDraggingCity = false;
            // 位置已更新，无需额外操作
        }
        isDragging = false;
    });
    canvas.addEventListener('mouseleave', () => {
        isDraggingCity = false;
        isDragging = false;
    });
    
    // 缩放
    canvas.addEventListener('wheel', e => {
        e.preventDefault();
        const delta = e.deltaY > 0 ? 0.9 : 1.1;
        mapScale = Math.max(0.5, Math.min(3, mapScale * delta));
        drawMap();
    });
    
    // 点击城池
    canvas.addEventListener('click', e => {
        if (!mapData) return;
        if (editMode) return; // 编辑模式已在mousedown处理
        
        const rect = canvas.getBoundingClientRect();
        const mx = (e.clientX - rect.left - mapOffsetX) / mapScale;
        const my = (e.clientY - rect.top - mapOffsetY) / mapScale;
        for (const city of mapData.cities) {
            const cx = city.x * CELL + CELL / 2;
            const cy = city.y * CELL + CELL / 2;
            if (Math.abs(mx - cx) < CELL && Math.abs(my - cy) < CELL) {
                showCityDetail(city.id);
                return;
            }
        }
    });
    window.addEventListener('resize', () => { resizeCanvas(); drawMap(); });
}

function resizeCanvas() {
    const canvas = $('#game-map');
    const panel = $('#map-panel');
    canvas.width = panel.clientWidth;
    canvas.height = panel.clientHeight;
    // 居中地图
    if (mapOffsetX === 0 && mapOffsetY === 0) {
        mapOffsetX = canvas.width / 2 - (MAP_W * CELL * mapScale) / 2;
        mapOffsetY = canvas.height / 2 - (MAP_H * CELL * mapScale) / 2;
    }
}

function drawMap() {
    const canvas = $('#game-map');
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.save();
    ctx.translate(mapOffsetX, mapOffsetY);
    ctx.scale(mapScale, mapScale);

    // 背景图片（放大50%使城池落在国境内）
    const bgW = MAP_W * CELL * 1.2;
    const bgH = MAP_H * CELL * 1.2;
    const bgOffsetX = (MAP_W * CELL - bgW) / 2;
    const bgOffsetY = (MAP_H * CELL - bgH) / 2;
    if (mapBackgroundImg) {
        ctx.drawImage(mapBackgroundImg, bgOffsetX, bgOffsetY, bgW, bgH);
    } else {
        // 如果图片未加载，使用纯色背景
        ctx.fillStyle = '#1a2a1a';
        ctx.fillRect(0, 0, MAP_W * CELL, MAP_H * CELL);
    }

    if (!mapData) { ctx.restore(); return; }
    const geo = mapData.geography;

    // 绘制地理要素
    if (geo) {
        // 海洋
        if (geo.seas) {
            ctx.fillStyle = 'rgba(30,60,120,0.5)';
            geo.seas.forEach(sea => {
                sea.points.forEach(p => ctx.fillRect(p.x * CELL, p.y * CELL, CELL, CELL));
            });
        }
        // 湖泊
        if (geo.lakes) {
            ctx.fillStyle = 'rgba(40,100,180,0.5)';
            geo.lakes.forEach(lake => {
                lake.points.forEach(p => ctx.fillRect(p.x * CELL, p.y * CELL, CELL, CELL));
            });
        }
        // 山脉
        if (geo.mountains) {
            ctx.fillStyle = 'rgba(100,80,60,0.6)';
            geo.mountains.forEach(mt => {
                mt.points.forEach(p => ctx.fillRect(p.x * CELL, p.y * CELL, CELL, CELL));
            });
        }
        // 河流
        if (geo.rivers) {
            ctx.strokeStyle = 'rgba(60,140,220,0.7)';
            ctx.lineWidth = 2;
            geo.rivers.forEach(river => {
                if (river.points.length < 2) return;
                ctx.beginPath();
                ctx.moveTo(river.points[0].x * CELL + CELL/2, river.points[0].y * CELL + CELL/2);
                for (let i = 1; i < river.points.length; i++) {
                    ctx.lineTo(river.points[i].x * CELL + CELL/2, river.points[i].y * CELL + CELL/2);
                }
                ctx.stroke();
            });
        }
        // 道路
        if (geo.roads) {
            ctx.strokeStyle = 'rgba(180,160,120,0.4)';
            ctx.lineWidth = 1;
            ctx.setLineDash([3, 3]);
            geo.roads.forEach(road => {
                if (road.points.length < 2) return;
                ctx.beginPath();
                ctx.moveTo(road.points[0].x * CELL + CELL/2, road.points[0].y * CELL + CELL/2);
                for (let i = 1; i < road.points.length; i++) {
                    ctx.lineTo(road.points[i].x * CELL + CELL/2, road.points[i].y * CELL + CELL/2);
                }
                ctx.stroke();
            });
            ctx.setLineDash([]);
        }
    }

    // 绘制城池
    mapData.cities.forEach(city => {
        const cx = city.x * CELL + CELL / 2;
        const cy = city.y * CELL + CELL / 2;
        const r = city.is_capital ? 7 : 5;
        const isMine = city.faction_id === selectedFactionId;
        const isSelected = editMode && selectedCityForEdit && selectedCityForEdit.id === city.id;

        // 势力领地范围
        ctx.fillStyle = city.color + '15';
        ctx.fillRect((city.x - 2) * CELL, (city.y - 2) * CELL, 5 * CELL, 5 * CELL);

        // 选中高亮
        if (isSelected) {
            ctx.fillStyle = 'rgba(255, 215, 0, 0.3)';
            ctx.beginPath();
            ctx.arc(cx, cy, r + 8, 0, Math.PI * 2);
            ctx.fill();
        }

        // 城池圆点
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fillStyle = city.color;
        ctx.fill();
        if (isMine || isSelected) {
            ctx.strokeStyle = '#ffd700';
            ctx.lineWidth = 2;
            ctx.stroke();
        }

        // 城池名称
        ctx.fillStyle = isSelected ? '#ffd700' : '#fff';
        ctx.font = `${isSelected ? 'bold ' : ''}${isMine ? 'bold ' : ''}10px sans-serif`;
        ctx.textAlign = 'center';
        ctx.fillText(city.name, cx, cy - r - 3);
    });

    ctx.restore();
}

// ===== 编辑模式切换 =====
function toggleEditMode() {
    console.log('toggleEditMode 被调用, 当前 editMode:', editMode);
    editMode = !editMode;
    selectedCityForEdit = null;
    const btn = $('#btn-edit-mode');
    console.log('按钮元素:', btn);
    if (editMode) {
        btn.textContent = '退出编辑';
        btn.classList.add('active');
        showToast('已进入编辑模式，点击城池选中后可拖动或编辑参数', 'info');
    } else {
        btn.textContent = '编辑地图';
        btn.classList.remove('active');
        showToast('已退出编辑模式', 'info');
        closeEditPanel();
    }
    drawMap();
}

// ===== 城市编辑面板 =====
function showEditPanel(city) {
    selectedCityForEdit = city;
    const panel = $('#edit-panel');
    panel.style.display = 'block';
    
    // 填充表单
    $('#edit-city-id').value = city.id;
    $('#edit-city-name').value = city.name;
    $('#edit-city-x').value = city.x;
    $('#edit-city-y').value = city.y;
    $('#edit-city-pop').value = city.population || 0;
    $('#edit-city-defense').value = city.defense || 0;
    $('#edit-city-wall').value = city.wall_level || 1;
    $('#edit-city-food').value = city.food_storage || 0;
    $('#edit-city-gold').value = city.gold_storage || 0;
    $('#edit-city-troops').value = city.troop_count || 0;
    $('#edit-city-food-prod').value = city.food_production || 0;
    $('#edit-city-gold-prod').value = city.gold_production || 0;
    $('#edit-city-capital').checked = city.is_capital || false;
    
    drawMap();
}

function closeEditPanel() {
    $('#edit-panel').style.display = 'none';
    selectedCityForEdit = null;
    drawMap();
}

// ===== 应用编辑变更 =====
function applyEditChanges() {
    if (!selectedCityForEdit) return;
    
    const cityId = parseInt($('#edit-city-id').value);
    const city = mapData.cities.find(c => c.id === cityId);
    if (!city) return;
    
    // 更新本地数据
    city.name = $('#edit-city-name').value;
    city.x = parseInt($('#edit-city-x').value);
    city.y = parseInt($('#edit-city-y').value);
    city.population = parseInt($('#edit-city-pop').value);
    city.defense = parseInt($('#edit-city-defense').value);
    city.wall_level = parseInt($('#edit-city-wall').value);
    city.food_storage = parseInt($('#edit-city-food').value);
    city.gold_storage = parseInt($('#edit-city-gold').value);
    city.troop_count = parseInt($('#edit-city-troops').value);
    city.food_production = parseInt($('#edit-city-food-prod').value);
    city.gold_production = parseInt($('#edit-city-gold-prod').value);
    city.is_capital = $('#edit-city-capital').checked;
    
    showToast(`城市 ${city.name} 参数已更新（未保存）`, 'success');
    drawMap();
}

// ===== 保存所有编辑 =====
async function saveAllEdits() {
    if (!mapData || !mapData.cities) return;
    
    // 构建保存数据
    const citiesData = mapData.cities.map(city => {
        return {
            Id: city.id,
            Name: city.name,
            FactionId: city.faction_id,
            X: city.x,
            Y: city.y,
            Population: city.population || 10000,
            Defense: city.defense || 50,
            WallLevel: city.wall_level || 1,
            FoodStorage: city.food_storage || 5000,
            GoldStorage: city.gold_storage || 2500,
            TroopCount: city.troop_count || 3000,
            Type: city.type ?? 3,
            FoodProduction: city.food_production || 500,
            GoldProduction: city.gold_production || 250,
            RecruitingSpeed: city.recruiting_speed || 200,
            IsCapital: city.is_capital || false
        };
    });
    
    try {
        const res = await api('/map/save', 'POST', { cities: citiesData });
        if (res.success) {
            showToast(`保存成功！备份文件：${res.backup}`, 'success');
        } else {
            showToast(`保存失败：${res.message}`, 'error');
        }
    } catch (e) {
        showToast(`保存出错：${e.message}`, 'error');
    }
}

// ===== 初始化 =====
(async function init() {
    // 绑定退出登录按钮
    const logoutBtn = document.getElementById('btn-logout');
    if (logoutBtn) logoutBtn.onclick = logout;
    
    // 验证登录状态
    try {
        const user = await api('/auth/me');
        if (user.username) {
            currentUser = user.username;
            showUserInfo();
            await initAfterLogin();
        } else {
            window.location.href = '/login';
        }
    } catch (e) {
        window.location.href = '/login';
    }
})();

// 登录后初始化
async function initAfterLogin() {
    const state = await api('/game/state');
    if (state.running) {
        selectedFactionId = state.player_faction?.id || 1;
        document.getElementById('start-screen').classList.remove('active');
        document.getElementById('game-screen').classList.add('active');
        await loadGameState();
        initMap();
    } else {
        // 临时初始化以获取势力列表
        await api('/game/new', 'POST', { faction_id: 1 });
        await initStartScreen();
    }
}

// ===== 编辑模式事件绑定 =====
function bindEditPanelEvents() {
    const closeEditBtn = document.getElementById('btn-close-edit');
    if (closeEditBtn) closeEditBtn.onclick = closeEditPanel;
    
    const applyEditBtn = document.getElementById('btn-apply-edit');
    if (applyEditBtn) applyEditBtn.onclick = applyEditChanges;
    
    const saveEditsBtn = document.getElementById('btn-save-edits');
    if (saveEditsBtn) saveEditsBtn.onclick = saveAllEdits;
}

// 立即绑定（脚本在body末尾加载，DOM已就绪）
bindEditPanelEvents();
