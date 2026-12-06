# うりねこ Blender版（静止画の試作）

ブラウザ版3Dダンスの見た目（顔・体の形）を作り直すための、Blenderのスクリプト一式です。
元の画像（片足で踊る黒猫うりねこ）のポーズと、キャラクター設定画（瓜模様・丸めの耳・金の鎖と青い星のペンダント）に合わせて作っています。

- `rig.py` … 体の各パーツの位置や大きさ（ポーズもここで決めています）
- `sdf.py` … 体を1つのなめらかな形として作り、毛の長さ・生える場所を計算して `body.npz` に保存
- `build.py` … Blenderで毛・目・口・ネックレス・ステージを組み立てて描画
- `post.py` … 光のにじみ（ブルーム）を足す仕上げ
- `renders/` … 試作の静止画（v1：最初の版、v2：設定画に合わせて目・耳・模様を直した版）

## 動かし方（Blender 5.3 の Python モジュール版）

```
pip install bpy==5.3.0 scikit-image
python sdf.py 0.0075                 # 体の形を作る（2分ほど）
python build.py out.png front 1 80   # 全身。face で顔のアップ、0 にすると毛なしの粘土表示
python -c "from post import bloom; bloom('out.png', 'out_glow.png')"
```
