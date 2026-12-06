"""
Komponen Ilustrasi Vektor 2D Posyandu Digital — JEJAK TUMBUH (Cream Mocha Edition).
Menampilkan 4 karakter utama dengan proporsi natural dan gaya visual konsisten:
1. Dokter
2. Kader Posyandu
3. Ibu Hamil
4. Balita
Berada di lingkungan Posyandu perdesaan yang ramah (Gedung Posyandu, Rumah,
Pepohonan rindang, Taman sederhana, dan elemen alam).
"""


def get_posyandu_animation_svg(is_dark: bool = False, focus_characters: bool = False) -> str:
    """Mengembalikan SVG ilustrasi Posyandu dengan 4 karakter utama dan lingkungan serasi."""
    sky_top = "#261F1B" if is_dark else "#F5EFE6"
    sky_bot = "#352B24" if is_dark else "#FFFDF9"
    ground_col = "#352B24" if is_dark else "#E8DCCB"
    ground_grad = "#261F1B" if is_dark else "#D6C5B2"
    wall_col = "#46372E" if is_dark else "#FFFFFF"
    wall_border = "#C8B6A6" if is_dark else "#A68A76"
    roof_col = "#8C715E" if is_dark else "#C8B6A6"
    text_col = "#F5EFE6" if is_dark else "#46372E"
    tip_bg = "#46372E" if is_dark else "#FFFFFF"
    stroke_char = "#46372E"

    view_box = "0 0 960 440"
    svg_class = "posyandu-animation-svg"
    container_open = "" if focus_characters else '<div class="posyandu-scenery-container">'
    container_close = "" if focus_characters else "</div>"
    container_style = "" if focus_characters else f"""
        .posyandu-scenery-container {{
            width: 100%; max-width: 960px; margin: 1.5rem auto 2.5rem;
            border-radius: 26px; overflow: hidden;
            box-shadow: 0 16px 40px {"rgba(0,0,0,0.28)" if is_dark else "rgba(70,55,46,0.12)"};
            border: 2px solid {"rgba(200,182,166,0.35)" if is_dark else "rgba(200,182,166,0.65)"};
            background: {"#261F1B" if is_dark else "#FFFDF9"}; position: relative;
        }}
    """

    return f"""
    {container_open}
    <style>
        {container_style}

        @keyframes cloudFloatLeft {{
            0%, 100% {{ transform: translateX(-18px); }}
            50% {{ transform: translateX(22px); }}
        }}
        @keyframes cloudFloatRight {{
            0%, 100% {{ transform: translateX(16px); }}
            50% {{ transform: translateX(-20px); }}
        }}
        @keyframes treeSway {{
            0%, 100% {{ transform: rotate(0deg); }}
            50% {{ transform: rotate(1.2deg); }}
        }}
        @keyframes butterflyFly {{
            0%, 100% {{ transform: translate(0px, 0px); }}
            35% {{ transform: translate(22px, -12px); }}
            70% {{ transform: translate(42px, 6px); }}
        }}
        @keyframes dokterBreath {{
            0%, 100% {{ transform: translateY(0px); }}
            50% {{ transform: translateY(-2.5px); }}
        }}
        @keyframes kaderIdle {{
            0%, 100% {{ transform: translateY(0px); }}
            50% {{ transform: translateY(-2.5px); }}
        }}
        @keyframes waveArmFriendly {{
            0%, 100% {{ transform: rotate(-4deg); }}
            40% {{ transform: rotate(12deg); }}
            70% {{ transform: rotate(-2deg); }}
        }}
        @keyframes maternalBreathGentle {{
            0%, 100% {{ transform: translateY(0px); }}
            50% {{ transform: translateY(-2.5px); }}
        }}
        @keyframes caressBelly {{
            0%, 100% {{ transform: translate(0px, 0px) rotate(0deg); }}
            50% {{ transform: translate(2px, -1.5px) rotate(2deg); }}
        }}
        @keyframes balitaJoyHop {{
            0%, 100% {{ transform: translateY(0px); }}
            45% {{ transform: translateY(-6px); }}
        }}
        @keyframes ballRollBounce {{
            0%, 100% {{ transform: translateY(0px) rotate(0deg); }}
            45% {{ transform: translateY(-4px) rotate(18deg); }}
        }}

        .anim-cloud-1 {{ animation: cloudFloatLeft 18s ease-in-out infinite; }}
        .anim-cloud-2 {{ animation: cloudFloatRight 22s ease-in-out infinite; }}
        .anim-tree-l {{ animation: treeSway 6.5s ease-in-out infinite; transform-origin: 60px 336px; }}
        .anim-tree-r {{ animation: treeSway 7.5s ease-in-out infinite; transform-origin: 894px 336px; animation-delay: -2s; }}
        .anim-butterfly {{ animation: butterflyFly 11s ease-in-out infinite; }}

        .anim-dokter {{
            animation: dokterBreath 4.2s ease-in-out infinite;
            transform-box: fill-box;
            transform-origin: center bottom;
            transition: transform 0.3s ease, filter 0.3s ease;
        }}
        .anim-kader {{
            animation: kaderIdle 3.8s ease-in-out infinite;
            transform-box: fill-box;
            transform-origin: center bottom;
            transition: transform 0.3s ease, filter 0.3s ease;
        }}
        .anim-waving-arm {{
            animation: waveArmFriendly 3.2s ease-in-out infinite;
            transform-box: fill-box;
            transform-origin: 15% 85%;
        }}
        .anim-pregnant {{
            animation: maternalBreathGentle 4.4s ease-in-out infinite;
            transform-box: fill-box;
            transform-origin: center bottom;
            transition: transform 0.3s ease, filter 0.3s ease;
        }}
        .anim-pregnant-hand {{
            animation: caressBelly 4.4s ease-in-out infinite;
            transform-box: fill-box;
            transform-origin: center;
        }}
        .anim-child {{
            animation: balitaJoyHop 2.8s cubic-bezier(0.34, 1.3, 0.64, 1) infinite;
            transform-box: fill-box;
            transform-origin: center bottom;
            transition: transform 0.3s ease, filter 0.3s ease;
        }}
        .anim-ball {{
            animation: ballRollBounce 2.8s ease-in-out infinite;
            transform-box: fill-box;
            transform-origin: center;
        }}

        .interactive-elem {{
            cursor: pointer;
            outline: none;
        }}
        .interactive-elem:hover,
        .interactive-elem:focus-visible {{
            filter: drop-shadow(0 8px 14px rgba(140, 113, 94, 0.38));
        }}
        .tooltip-bubble {{
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.25s ease, transform 0.25s ease;
            transform: translateY(6px);
        }}
        .interactive-elem:hover + .tooltip-bubble,
        .interactive-elem:focus + .tooltip-bubble {{
            opacity: 1;
            transform: translateY(0);
        }}

        @media (prefers-reduced-motion: reduce) {{
            .posyandu-animation-svg * {{
                animation: none !important;
                transition: none !important;
            }}
        }}
    </style>

    <svg class="{svg_class}" viewBox="{view_box}" width="100%" height="auto"
         style="display:block;" xmlns="http://www.w3.org/2000/svg"
         role="img" aria-label="Ilustrasi lingkungan Posyandu Digital bersama Dokter, Kader, Ibu Hamil, dan Balita">
        <defs>
            <linearGradient id="skyGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stop-color="{sky_top}" />
                <stop offset="100%" stop-color="{sky_bot}" />
            </linearGradient>
            <linearGradient id="groundGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stop-color="{ground_col}" />
                <stop offset="100%" stop-color="{ground_grad}" />
            </linearGradient>
            <linearGradient id="hillGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stop-color="#D7E2CE" />
                <stop offset="100%" stop-color="#BDD0B2" />
            </linearGradient>
            <linearGradient id="roofGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="{roof_col}" />
                <stop offset="100%" stop-color="#8C715E" />
            </linearGradient>
            <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
                <feDropShadow dx="0" dy="4" stdDeviation="4" flood-color="#46372E" flood-opacity="0.12" />
            </filter>
        </defs>

        <!-- ══════════ 1. LANGIT, MATAHARI & AWAN ══════════ -->
        <rect width="960" height="440" fill="url(#skyGrad)" />
        <circle cx="480" cy="72" r="46" fill="#FDE68A" opacity="0.42" />
        <circle cx="480" cy="72" r="28" fill="#FCD34D" opacity="0.58" />

        <g class="anim-cloud-1" opacity="0.85">
            <ellipse cx="185" cy="72" rx="46" ry="20" fill="#FFFFFF" />
            <ellipse cx="218" cy="63" rx="34" ry="22" fill="#FFFFFF" />
            <ellipse cx="248" cy="74" rx="36" ry="17" fill="#FFFFFF" />
        </g>
        <g class="anim-cloud-2" opacity="0.85">
            <ellipse cx="725" cy="80" rx="48" ry="20" fill="#FFFFFF" />
            <ellipse cx="760" cy="70" rx="36" ry="22" fill="#FFFFFF" />
            <ellipse cx="790" cy="82" rx="34" ry="16" fill="#FFFFFF" />
        </g>

        <!-- Perbukitan lembut -->
        <path d="M0,315 Q180,255 360,295 Q560,250 740,292 Q860,268 960,288 L960,440 L0,440 Z"
              fill="url(#hillGrad)" opacity="0.65" />

        <!-- ══════════ 2. GEDUNG POSYANDU (KIRI) & RUMAH WARGA (KANAN) ══════════ -->
        <g class="scene-building">
            <!-- Gedung Posyandu -->
            <rect x="115" y="185" width="195" height="135" rx="8" fill="{wall_col}" stroke="{wall_border}" stroke-width="2" />
            <polygon points="212,115 95,188 330,188" fill="url(#roofGrad)" stroke="{stroke_char}" stroke-width="1.8" stroke-linejoin="round" />
            <rect x="150" y="142" width="124" height="30" rx="7" fill="#FFFDF9" stroke="{wall_border}" stroke-width="1.5" />
            <text x="212" y="156" font-size="9.5" font-weight="800" font-family="'Plus Jakarta Sans', sans-serif" fill="#46372E" text-anchor="middle">POSYANDU MAWAR</text>
            <text x="212" y="167" font-size="7" font-weight="600" font-family="'Plus Jakarta Sans', sans-serif" fill="#8C715E" text-anchor="middle">Sehat Ibu &amp; Anak</text>
            <!-- Pintu & Jendela Posyandu -->
            <rect x="192" y="246" width="40" height="74" rx="20" fill="#C8B6A6" stroke="{wall_border}" stroke-width="1.6" />
            <circle cx="224" cy="285" r="2.8" fill="#FFFFFF" />
            <rect x="135" y="218" width="38" height="38" rx="6" fill="#DBEAFE" stroke="{wall_border}" stroke-width="1.5" />
            <line x1="154" y1="218" x2="154" y2="256" stroke="{wall_border}" stroke-width="1.2" />
            <rect x="252" y="218" width="38" height="38" rx="6" fill="#DBEAFE" stroke="{wall_border}" stroke-width="1.5" />
            <line x1="271" y1="218" x2="271" y2="256" stroke="{wall_border}" stroke-width="1.2" />

            <!-- Rumah Warga Ramah (Kanan) -->
            <rect x="668" y="205" width="160" height="115" rx="8" fill="#FAF7F2" stroke="{wall_border}" stroke-width="2" />
            <polygon points="748,142 652,208 844,208" fill="#B59B87" stroke="{stroke_char}" stroke-width="1.8" stroke-linejoin="round" />
            <rect x="700" y="248" width="34" height="72" rx="6" fill="#A68A76" stroke="{stroke_char}" stroke-width="1.5" />
            <rect x="756" y="230" width="46" height="38" rx="6" fill="#DBEAFE" stroke="{wall_border}" stroke-width="1.5" />
            <line x1="779" y1="230" x2="779" y2="268" stroke="{wall_border}" stroke-width="1.2" />
        </g>

        <!-- Pepohonan Rindang -->
        <g class="anim-tree-l">
            <rect x="52" y="232" width="16" height="104" rx="6" fill="#8C6239" stroke="{stroke_char}" stroke-width="1.5" />
            <circle cx="60" cy="195" r="42" fill="#5F9A6E" />
            <circle cx="34" cy="208" r="28" fill="#77B286" />
            <circle cx="86" cy="208" r="28" fill="#4D855B" />
            <circle cx="60" cy="166" r="28" fill="#85BD93" />
        </g>
        <g class="anim-tree-r">
            <rect x="886" y="226" width="16" height="110" rx="6" fill="#8C6239" stroke="{stroke_char}" stroke-width="1.5" />
            <circle cx="894" cy="188" r="44" fill="#5F9A6E" />
            <circle cx="866" cy="202" r="29" fill="#77B286" />
            <circle cx="922" cy="202" r="29" fill="#4D855B" />
            <circle cx="894" cy="158" r="28" fill="#85BD93" />
        </g>

        <!-- Taman & Jalan Setapak Simetris -->
        <rect x="0" y="320" width="960" height="120" fill="url(#groundGrad)" />
        <path d="M185,440 Q320,360 480,358 Q640,360 775,440 Z" fill="#F5EFE6" opacity="0.85" />
        <!-- Semak & Bunga Taman Sederhana -->
        <g>
            <ellipse cx="130" cy="336" rx="34" ry="14" fill="#77B286" />
            <circle cx="118" cy="328" r="4.5" fill="#F9A8D4" />
            <circle cx="142" cy="329" r="4.5" fill="#FCD34D" />
            <ellipse cx="830" cy="336" rx="34" ry="14" fill="#77B286" />
            <circle cx="818" cy="328" r="4.5" fill="#FCD34D" />
            <circle cx="842" cy="329" r="4.5" fill="#F9A8D4" />
        </g>

        <!-- Kupu-kupu -->
        <g class="anim-butterfly">
            <ellipse cx="482" cy="168" rx="6" ry="4" fill="#A68A76" />
            <ellipse cx="492" cy="168" rx="6" ry="4" fill="#A68A76" />
            <circle cx="487" cy="170" r="2" fill="#46372E" />
        </g>

        <!-- ══════════ 3. EMPAT KARAKTER UTAMA SIMETRIS ══════════ -->
        <!-- Posisi horizontal seimbang: Dokter (250), Kader (395), Ibu Hamil (545), Balita (690) -->

        <!-- Bayangan pijakan tetap di tanah agar karakter tidak melayang saat bernapas/melompat -->
        <ellipse cx="250" cy="378" rx="28" ry="6.5" fill="rgba(70,55,46,0.16)" />
        <ellipse cx="395" cy="378" rx="28" ry="6.5" fill="rgba(70,55,46,0.16)" />
        <ellipse cx="545" cy="378" rx="28" ry="6.5" fill="rgba(70,55,46,0.16)" />
        <ellipse cx="690" cy="378" rx="22" ry="5.5" fill="rgba(70,55,46,0.16)" />

        <!-- KARAKTER 1: DOKTER -->
        <g class="interactive-elem anim-dokter" tabindex="0" role="img" aria-label="Dokter Posyandu">
            <!-- Kaki & Sepatu -->
            <rect x="237" y="328" width="10" height="44" rx="5" fill="#475569" stroke="{stroke_char}" stroke-width="1.6" />
            <rect x="253" y="328" width="10" height="44" rx="5" fill="#475569" stroke="{stroke_char}" stroke-width="1.6" />
            <ellipse cx="242" cy="374" rx="9" ry="4.5" fill="#334155" />
            <ellipse cx="258" cy="374" rx="9" ry="4.5" fill="#334155" />
            <!-- Jas Dokter Putih & Kemeja Dalam -->
            <path d="M225,250 Q250,244 275,250 L280,332 L220,332 Z" fill="#FFFFFF" stroke="{stroke_char}" stroke-width="1.8" stroke-linejoin="round" />
            <polygon points="242,248 258,248 250,278" fill="#DBEAFE" stroke="{stroke_char}" stroke-width="1.3" />
            <!-- Leher -->
            <rect x="245" y="236" width="10" height="13" rx="4" fill="#FCD3AD" stroke="{stroke_char}" stroke-width="1.2" />
            <!-- Papan Catatan Medis -->
            <rect x="210" y="274" width="22" height="28" rx="4" fill="#C8B6A6" stroke="{stroke_char}" stroke-width="1.5" />
            <rect x="214" y="280" width="14" height="16" rx="2" fill="#FFFFFF" />
            <!-- Stetoskop -->
            <path d="M239,248 Q250,282 261,248" fill="none" stroke="#2B6CB0" stroke-width="2.5" stroke-linecap="round" />
            <circle cx="250" cy="272" r="4.5" fill="#2B6CB0" stroke="#FFFFFF" stroke-width="1.2" />
            <!-- Kepala, Rambut, Alis & Ekspresi Ramah -->
            <circle cx="250" cy="218" r="21" fill="#FDE0C2" stroke="{stroke_char}" stroke-width="1.8" />
            <path d="M229,216 Q230,192 250,192 Q270,192 271,216 Q262,204 250,204 Q238,204 229,216 Z" fill="#46372E" />
            <path d="M239,213 Q243,211 247,213" fill="none" stroke="#46372E" stroke-width="1.4" stroke-linecap="round" />
            <path d="M253,213 Q257,211 261,213" fill="none" stroke="#46372E" stroke-width="1.4" stroke-linecap="round" />
            <circle cx="243" cy="218" r="2.2" fill="#46372E" />
            <circle cx="257" cy="218" r="2.2" fill="#46372E" />
            <path d="M244,226 Q250,231 256,226" fill="none" stroke="#46372E" stroke-width="1.8" stroke-linecap="round" />
            <circle cx="238" cy="223" r="3.5" fill="#FDA4AF" opacity="0.45" />
            <circle cx="262" cy="223" r="3.5" fill="#FDA4AF" opacity="0.45" />
        </g>
        <g class="tooltip-bubble">
            <rect x="165" y="102" width="170" height="48" rx="10" fill="{tip_bg}" stroke="#2B6CB0" stroke-width="1.6" filter="url(#softGlow)" />
            <text x="250" y="122" font-size="10" font-weight="800" fill="#2B6CB0" text-anchor="middle">Dokter Pendamping</text>
            <text x="250" y="138" font-size="8.5" fill="{text_col}" text-anchor="middle">Konsultasi &amp; Rujukan Kesehatan</text>
        </g>

        <!-- KARAKTER 2: KADER POSYANDU -->
        <g class="interactive-elem anim-kader" tabindex="0" role="img" aria-label="Kader Posyandu">
            <!-- Kaki & Sepatu -->
            <rect x="382" y="330" width="10" height="42" rx="5" fill="#46372E" />
            <rect x="398" y="330" width="10" height="42" rx="5" fill="#46372E" />
            <ellipse cx="387" cy="374" rx="9" ry="4.5" fill="#261F1B" />
            <ellipse cx="403" cy="374" rx="9" ry="4.5" fill="#261F1B" />
            <!-- Tunik Kader Cream Mocha + Rompi Sage -->
            <path d="M371,252 Q395,246 419,252 L424,334 L366,334 Z" fill="#FFFFFF" stroke="{stroke_char}" stroke-width="1.8" stroke-linejoin="round" />
            <path d="M376,251 L414,251 L416,306 L374,306 Z" fill="#B7DCCB" stroke="#2E7D32" stroke-width="1.4" />
            <!-- Buku KMS -->
            <rect x="357" y="274" width="20" height="25" rx="4" fill="#A68A76" stroke="{stroke_char}" stroke-width="1.4" />
            <text x="367" y="290" font-size="7" font-weight="800" fill="#FFFFFF" text-anchor="middle">KMS</text>
            <!-- Lengan Melambai -->
            <g class="anim-waving-arm">
                <path d="M416,258 Q436,240 444,220" stroke="#FFFFFF" stroke-width="10" stroke-linecap="round" fill="none" />
                <path d="M416,258 Q436,240 444,220" stroke="{stroke_char}" stroke-width="1.6" stroke-linecap="round" fill="none" />
                <circle cx="445" cy="218" r="6.5" fill="#FDE0C2" stroke="{stroke_char}" stroke-width="1.4" />
            </g>
            <!-- Kerudung Mocha & Wajah -->
            <ellipse cx="395" cy="219" rx="23" ry="26" fill="#A68A76" stroke="{stroke_char}" stroke-width="1.8" />
            <path d="M373,225 Q376,249 395,252 Q414,249 417,225 Z" fill="#8C715E" />
            <circle cx="395" cy="221" r="16.5" fill="#FDE0C2" stroke="{stroke_char}" stroke-width="1.5" />
            <path d="M385,214 Q389,212 392,214" fill="none" stroke="#46372E" stroke-width="1.3" stroke-linecap="round" />
            <path d="M398,214 Q401,212 405,214" fill="none" stroke="#46372E" stroke-width="1.3" stroke-linecap="round" />
            <circle cx="389" cy="219" r="2.1" fill="#46372E" />
            <circle cx="401" cy="219" r="2.1" fill="#46372E" />
            <path d="M390,227 Q395,232 400,227" fill="none" stroke="#46372E" stroke-width="1.7" stroke-linecap="round" />
            <circle cx="385" cy="224" r="3.2" fill="#FDA4AF" opacity="0.45" />
            <circle cx="405" cy="224" r="3.2" fill="#FDA4AF" opacity="0.45" />
        </g>
        <g class="tooltip-bubble">
            <rect x="310" y="102" width="170" height="48" rx="10" fill="{tip_bg}" stroke="#059669" stroke-width="1.6" filter="url(#softGlow)" />
            <text x="395" y="122" font-size="10" font-weight="800" fill="#059669" text-anchor="middle">Kader Posyandu</text>
            <text x="395" y="138" font-size="8.5" fill="{text_col}" text-anchor="middle">Penimbangan &amp; Edukasi Warga</text>
        </g>

        <!-- KARAKTER 3: IBU HAMIL -->
        <g class="interactive-elem anim-pregnant" tabindex="0" role="img" aria-label="Ibu Hamil">
            <!-- Kaki & Sepatu -->
            <rect x="532" y="332" width="10" height="40" rx="5" fill="#6E5B50" />
            <rect x="548" y="332" width="10" height="40" rx="5" fill="#6E5B50" />
            <ellipse cx="537" cy="374" rx="9" ry="4.5" fill="#46372E" />
            <ellipse cx="553" cy="374" rx="9" ry="4.5" fill="#46372E" />
            <!-- Gaun Ibu Hamil Warm Cream Mocha -->
            <path d="M523,254 Q515,295 519,336 L571,336 Q576,295 567,254 Q545,247 523,254 Z" fill="#F4C7B8" stroke="{stroke_char}" stroke-width="1.8" stroke-linejoin="round" />
            <ellipse cx="546" cy="300" rx="23" ry="19" fill="#EDB5A3" />
            <circle cx="545" cy="260" r="4.5" fill="#C0392B" opacity="0.7" />
            <!-- Tangan Mengelus Perut -->
            <path class="anim-pregnant-hand" d="M528,266 Q544,292 556,298" stroke="#FDE0C2" stroke-width="7.5" stroke-linecap="round" fill="none" />
            <path class="anim-pregnant-hand" d="M528,266 Q544,292 556,298" stroke="{stroke_char}" stroke-width="1.3" stroke-linecap="round" fill="none" />
            <!-- Kerudung & Wajah -->
            <ellipse cx="545" cy="221" rx="22" ry="25" fill="#8C715E" stroke="{stroke_char}" stroke-width="1.8" />
            <path d="M524,227 Q527,250 545,253 Q563,250 566,227 Z" fill="#6E5B50" />
            <circle cx="545" cy="223" r="16" fill="#FDE0C2" stroke="{stroke_char}" stroke-width="1.5" />
            <path d="M535,216 Q539,214 542,216" fill="none" stroke="#46372E" stroke-width="1.3" stroke-linecap="round" />
            <path d="M548,216 Q551,214 555,216" fill="none" stroke="#46372E" stroke-width="1.3" stroke-linecap="round" />
            <circle cx="539" cy="221" r="2" fill="#46372E" />
            <circle cx="551" cy="221" r="2" fill="#46372E" />
            <path d="M540,229 Q545,234 550,229" fill="none" stroke="#46372E" stroke-width="1.7" stroke-linecap="round" />
            <circle cx="535" cy="226" r="3.2" fill="#FDA4AF" opacity="0.45" />
            <circle cx="555" cy="226" r="3.2" fill="#FDA4AF" opacity="0.45" />
        </g>
        <g class="tooltip-bubble">
            <rect x="460" y="102" width="170" height="48" rx="10" fill="{tip_bg}" stroke="#8C715E" stroke-width="1.6" filter="url(#softGlow)" />
            <text x="545" y="122" font-size="10" font-weight="800" fill="#8C715E" text-anchor="middle">Ibu Hamil</text>
            <text x="545" y="138" font-size="8.5" fill="{text_col}" text-anchor="middle">Pantauan ANC 10T &amp; Buku KIA</text>
        </g>

        <!-- KARAKTER 4: BALITA SEHAT -->
        <g class="interactive-elem anim-child" id="balita-group" tabindex="0" role="img" aria-label="Balita Sehat">
            <!-- Kaki & Sepatu -->
            <rect x="679" y="344" width="8.5" height="26" rx="4" fill="#D97706" stroke="{stroke_char}" stroke-width="1.4" />
            <rect x="692" y="344" width="8.5" height="26" rx="4" fill="#D97706" stroke="{stroke_char}" stroke-width="1.4" />
            <ellipse cx="683" cy="372" rx="8" ry="4.5" fill="#78350F" />
            <ellipse cx="696" cy="372" rx="8" ry="4.5" fill="#78350F" />
            <!-- Baju Balita -->
            <rect x="673" y="308" width="34" height="40" rx="10" fill="#BFD7EA" stroke="{stroke_char}" stroke-width="1.8" />
            <circle cx="690" cy="328" r="5" fill="#A68A76" opacity="0.7" />
            <!-- Leher Balita -->
            <rect x="686" y="301" width="8" height="9" rx="3" fill="#FCD3AD" />
            <!-- Lengan -->
            <path d="M673,316 Q660,304 658,294" stroke="#FDE0C2" stroke-width="7" stroke-linecap="round" fill="none" />
            <path d="M707,316 Q720,304 722,294" stroke="#FDE0C2" stroke-width="7" stroke-linecap="round" fill="none" />
            <!-- Kepala & Topi -->
            <circle cx="690" cy="288" r="19" fill="#FDE0C2" stroke="{stroke_char}" stroke-width="1.8" />
            <path d="M671,280 Q690,260 709,280 Z" fill="#A68A76" stroke="{stroke_char}" stroke-width="1.6" />
            <circle cx="690" cy="264" r="4.5" fill="#FDE047" stroke="{stroke_char}" stroke-width="1.2" />
            <circle cx="684" cy="288" r="2.1" fill="#46372E" />
            <circle cx="696" cy="288" r="2.1" fill="#46372E" />
            <path d="M685,296 Q690,301 695,296" fill="none" stroke="#46372E" stroke-width="1.7" stroke-linecap="round" />
            <circle cx="680" cy="293" r="3.2" fill="#FDA4AF" opacity="0.5" />
            <circle cx="700" cy="293" r="3.2" fill="#FDA4AF" opacity="0.5" />
            <!-- Bola Mainan -->
            <g class="anim-ball">
                <circle cx="734" cy="360" r="14" fill="#A68A76" stroke="{stroke_char}" stroke-width="1.6" />
                <path d="M724,352 Q734,360 744,352" stroke="#FDE68A" stroke-width="3" fill="none" />
                <path d="M724,368 Q734,360 744,368" stroke="#E8DCCB" stroke-width="3" fill="none" />
            </g>
        </g>
        <g class="tooltip-bubble">
            <rect x="605" y="168" width="170" height="48" rx="10" fill="{tip_bg}" stroke="#D97706" stroke-width="1.6" filter="url(#softGlow)" />
            <text x="690" y="188" font-size="10" font-weight="800" fill="#D97706" text-anchor="middle">Balita Sehat</text>
            <text x="690" y="204" font-size="8.5" fill="{text_col}" text-anchor="middle">Pantauan KMS &amp; Z-Score WHO</text>
        </g>
    </svg>
    {container_close}
    """
