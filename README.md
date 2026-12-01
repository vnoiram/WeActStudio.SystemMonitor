# WeAct Studio System Monitor
Open source system monitor and photo album software base on Python  
> Modified from https://github.com/mathoudebine/turing-smart-screen-python  

## WADFS-35 音楽表示版（Windows）

1. [メーカー版 V1.0.0.9](https://sourceforge.net/projects/weact-studio-system-monitor/files/Software/V1.0.0.9/) を用意し、`System Monitor Configure.bat` と `Python` があるフォルダーを、書き込み可能な場所へ丸ごとコピーします。
2. Release 添付の `WADFS-35-NowPlaying-Addon.zip` をそのコピーに上書き展開します。以前の常駐モニターを終了し、コピー先の `System Monitor Configure.bat` を起動します。320×480 の WeAct Studio Display FS V1 とテーマ `NowPlayingLyrics` を選び、保存して実行します。テーマの保存先を別フォルダーに設定している場合は、そこへ `res/themes/NowPlayingLyrics` をコピーしてください。実機なしの場合は 320×480 のシミュレーターを選べます。
3. Windows のメディアコントロールに対応するプレイヤーで再生します。曲名・アーティスト・アルバム・ジャケット・再生時間はプレイヤーが提供する項目を表示します。音楽だけ表示する場合は、ハードウェアセンサーを「Fake static data」に設定できます。PC の温度なども表示するテーマに切り替える場合は設定画面でセンサーを選び直してください。

**同期歌詞**は、まずテーマ内の `lyrics` フォルダーから UTF-8 の `アーティスト - 曲名.lrc` または `曲名.lrc` を探します。ファイル名に使えない記号はアンダースコアに置き換えます。対応する歌詞がなければ、既定の音楽テーマは曲名・アーティスト・アルバム・曲の長さを LRCLIB に送り、同期歌詞を検索します。歌詞や再生位置を取得できない曲では同期表示に制約があります。

曲名・アーティスト・アルバム・再生時間で一致しない場合は、LRCLIB の検索候補を照合します。全角・半角、公式 MV の表記、キャラクターの CV 表記と TV サイズ表記に対応します。再生時間が分かる場合は差が2秒以内の候補に絞り、同順位に異なる同期歌詞が残る場合は表示を見送ります。

**テーマ編集**を開き、`media_get → lyrics` を選ぶと、プレビューを見ながら表示位置・フォント・大きさ・色を変更できます。`ONLINE` をオフにするとローカル歌詞だけを使います。`LYRICS_DIR` に絶対パスを入力すると、複数のテーマで歌詞フォルダーを共有できます。編集後は「Save to file」で保存してください。

## Support Hardware
* **WeAct Studio Display FS V1(3.5Inch)**  
Resolution: 320 x 480 RGB565  
Communication Mode: USB2.0 FS (CDC)  
Sensor: Humidity + Temperature  
Size: 58.5mm x 87.7mm x 9.0mm  
* **WeAct Studio Display FS V1(0.96Inch)**  
Resolution: 80 x 160 RGB565  
Communication Mode: USB2.0 FS (CDC)  
Sensor: None
Size: 43mm x 14.5mm

## Software usage considerations
1. You must manually cancel bootstrap before uninstall software
2. If you want to update the software, backup the res/themes directory manually

## Hardware usage considerations
**Display FS V1(3.5Inch)**  
1. Make sure to separate the Velcro before you begin to paste it  
2. After using Velcro to secure the screen, use slow force if you want to remove it  
3. If the shell is unstable, use the attached cushion to reinforce it  

**Display FS V1(0.96Inch)**  
1. The unused side of the USB interface needs to be pasted with a plastic sheet  
```
/*---------------------------------------
- WeAct Studio Official Link
- taobao: weactstudio.taobao.com
- aliexpress: weactstudio.aliexpress.com
- github: github.com/WeActStudio
- gitee: gitee.com/WeAct-TC
- blog: www.weact-tc.cn
---------------------------------------*/
```

### Windows x64 単体版

Release の `WADFS-35-NowPlaying-Windows-x64.zip` を書き込み可能な場所に展開し、`WADFS-35/System Monitor Configure.bat` を起動します。メーカー版や Python のインストールは不要です。USB の 320×480 モデル、または仮想 LCD を選べます。

単体版はこの fork のソース、独立した CPython 3.12 x64 と Python パッケージから組み立てます。日本語フォント Noto Sans JP と音楽テーマを同梱し、GUI でテーマの作成・複製・編集ができます。USB は標準の非圧縮転送を使用します。LibreHardwareMonitor とメーカーのドライバーは同梱していません。

再ビルドは Git と Visual Studio C++ Build Tools（Windows SDK を含む）が使える Windows x64 で `powershell -ExecutionPolicy Bypass -File packaging/build-windows.ps1` を実行します。ビルド対象はチェックアウトの HEAD です。成果物は `dist/WADFS-35-NowPlaying-Windows-x64.zip` に生成されます。
