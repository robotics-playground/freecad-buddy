set -u
B=/tmp/fcb-verify-144
F=$B/mut/src/freecad_buddy/usecases/script_exec.py
run() { cd $B/infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$B/infc/home FREECAD_BUDDY_WORKDIR=$B/infc/workdir /opt/freecad/AppRun freecadcmd -u $B/infc/user.cfg -s $B/infc/system.cfg $B/run_one.py 2>&1 | grep -E "^RESULT|^FAIL:|^ERROR:" ; }
rm -rf $B/mut && cp -r $B/repo $B/mut
echo "== baseline"; run
cp $F $F.orig
python3 - "$F" <<'PY'
import sys; p=sys.argv[1]; s=open(p).read()
old="    if seconds > cap_s:\n        raise ValidationError("; assert s.count(old)==1
open(p,"w").write(s.replace(old,"    if seconds > cap_s:\n        return cap_s\n        raise ValidationError("))
PY
echo "== M7 clamp"; run
cp $F.orig $F
sed -i 's/^DEFAULT_TIMEOUT_S = 120.0/DEFAULT_TIMEOUT_S = 30.0/' $F; grep -c "DEFAULT_TIMEOUT_S = 30.0" $F
echo "== M8 default 30"; run
cp $F.orig $F
