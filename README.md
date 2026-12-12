1. updater.py           → APP_VERSION = "X.Y.Z"
2. version.json         → "version": "X.Y.Z", "url": ".../vX.Y.Z/ZipperCalc.exe"
3. python -m PyInstaller --onefile --windowed --name "ZipperCalc" zipper_calc.py
4. Copy-Item update_config.json dist\ -Force
5. git add . ; git commit -m "vX.Y.Z: ..." ; git push
6. GitHub → новый релиз с тегом vX.Y.Z → прикрепить новый exe