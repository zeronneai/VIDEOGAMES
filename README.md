# RETA: de la calle al estadio

Mundo abierto en el navegador que mezcla futbol callejero, carreras y carrera de futbolista. Hecho con Blender (por código) y Three.js.

## Qué trae
- **Ciudad abierta** de 16 cuadras con tráfico, semáforos, peatones, día y noche, viento y lluvia. La lluvia quita agarre a los carros y acelera el balón. El viento mueve ropa, pasto, árboles, banderas y redes, y desvía el balón.
- **Futbol 3v3** (jaula con rebote), **7v7** y **11v11** (estadio y liga de 7 jornadas), con pases dirigidos a donde miras, pases elevados, tiros con efecto, cabezazos, fintas, barridas, porteros, faltas, penales, córners y bandas.
- **13 carros**, 9 a la venta (JDM, muscle, trocas, lowrider con hidráulicos, hot rod, rally, prototipo), derrape, nitro, choques y carrera callejera contra 3 rivales.
- **Tiendas**: tachones con atributos, uniformes, ropa, gorras, barbería, agencia y taller.
- Niveles, puntos de atributos, dinero y guardado automático en el dispositivo.

## Controles
| | A pie | Carro | Partido |
|---|---|---|---|
| WASD | Caminar | Manejar | Mover |
| Shift | Paso corto (siempre corre) | Nitro | Paso corto |
| Espacio | Brincar | Freno de mano | Regate según dirección / barrida |
| E | Entrar / subir | Bajar | |
| J, K, L | | | Pase o marcar, tiro (mantén), pase elevado |
| Q | | | Cambiar jugador |
| C / Tab | Cámara / menú | Cámara / menú | Menú |

También funciona con control y con botones en pantalla en celular.

En celular o control, la palanca hasta el fondo corre sola. En el lowrider, G hace brincar la suspensión.

## Desarrollo
```
npm install
npm run dev
npm run build
```
Los modelos se regeneran con `tools/build_characters.py`, `tools/drape.py` (tela simulada y horneada), `tools/build_anims.py`, `tools/import_cars.py`, `tools/import_props.py`, `tools/prep_textures.py` y `tools/prep_surfaces.py` (requieren `pip install bpy numpy opencv-python`).

## Créditos
- Cuerpo base: [MakeHuman](https://github.com/makehumancommunity/makehuman), assets CC0.
- Todos los carros: modelos de Daniel Zhabotinsky, licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), modificados (materiales, ruedas y optimización).
- Texturas, árboles y objetos de calle: [Poly Haven](https://polyhaven.com), CC0.
- Captura de movimiento: [mocap.cs.cmu.edu](http://mocap.cs.cmu.edu), Carnegie Mellon University, creada con fondos de NSF EIA-0196217. Conversión BVH de Bruce Hahne.
- Marcas, equipos, carros y tiendas son inventados.
