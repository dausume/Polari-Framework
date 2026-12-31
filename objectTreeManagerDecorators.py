#    Copyright (C) 2020  Dustin Etts
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.

#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.

#    You should have received a copy of the GNU General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.
from functools import wraps
from polariDataTyping.polyTyping import *
from objectTreeDecorators import TREE_OBJECT_INTERNAL_VARS
import objectTreeDecorators as _otd      # ct-1: the module-level trace-armed flag lives there (one global read)
from polariFiles.managedFiles import *
from polariFiles.managedExecutables import *
from polariNetworking.defineLocalSys import isoSys
from polariDBmanagement.managedDB import *
from polariApiServer.polariServer import polariServer
#from polariFiles.managedImages import *
from polariDataTyping.polariList import polariList
from polariFiles.dataChannels import *
import types, inspect, base64, json, os, threading, time, sqlite3
import psutil
from datetime import datetime

#: classes whose instances are re-created by the running process itself and must never be re-constructed from stored rows on boot
RUNTIME_SINGLETON_CLASSES = frozenset({'polariServer'})

def _withTreePathIndex(fn, *args, treePathIndex=None):
    """Call a managedDB serializer with the prebuilt tree-path index,
    falling back to the historical signature for any db double that has
    not been taught about it. Never changes what gets written."""
    if treePathIndex is None or not _takesTreePathIndex(fn):
        return fn(*args)
    return fn(*args, treePathIndex=treePathIndex)


_TREE_PATH_INDEX_SIGS = {}


def _takesTreePathIndex(fn):
    """Signature test, cached — never guessed from a caught TypeError,
    which would also swallow a real one raised inside the callee."""
    key = getattr(fn, '__qualname__', None) or repr(fn)
    if key not in _TREE_PATH_INDEX_SIGS:
        try:
            params = inspect.signature(fn).parameters
            _TREE_PATH_INDEX_SIGS[key] = 'treePathIndex' in params
        except Exception:
            _TREE_PATH_INDEX_SIGS[key] = False
    return _TREE_PATH_INDEX_SIGS[key]


# §51 addendum 3 — persistTree/_persistTreeAtomic are bound onto manager
# DOUBLES in several selftests (a SimpleNamespace carrying just db and
# objectTables). The bookkeeping below must therefore DEGRADE, not throw:
# a double without it simply behaves as it did before the addendum.
def _managerGeneration(mgr):
    try:
        return mgr.treeGeneration()
    except Exception:
        return None


def _managerTombstones(mgr):
    try:
        return mgr.currentTombstones()
    except Exception:
        return set()


def _managerClearTombstones(mgr, honoured, tombs=None, rewritten=None):
    """Clear what the flush honoured, plus what it SETTLED — the classes
    it rewrote whole, whose tombstoned rows are provably off disk now."""
    try:
        toClear = set(honoured)
        if tombs and rewritten:
            toClear |= mgr.settledTombstones(tombs, rewritten)
        return mgr.clearTombstones(toClear)
    except Exception:
        return 0


def _managerIsTombstoned(mgr, tombs, className, instanceId):
    if not tombs:
        return False
    try:
        return mgr.rowIsTombstoned(tombs, className, instanceId)
    except Exception:
        return False


def _managerDropTombstoned(mgr, prepared, tombs):
    if not tombs:
        return prepared, set()
    try:
        return mgr._dropTombstonedRows(prepared, tombs)
    except Exception:
        return prepared, set()


def _managerTreePathIndex(mgr):
    try:
        return mgr.buildTreePathIndex()
    except Exception:
        return None


def _managerNoteRestored(mgr, className):
    """Mark one class read-back, degrading for a double that has not been
    taught the bookkeeping (§66 addendum 6)."""
    try:
        return mgr.noteClassRestored(className)
    except Exception:
        return False


def _managerPendingRestore(mgr, classNames):
    """Which of `classNames` still have UNREAD persisted rows (§66 addendum 6).

    Degrades to "none" for any double that has not been taught the
    bookkeeping, exactly like the tombstone helpers above — a selftest's
    SimpleNamespace manager persists as it always did."""
    try:
        return mgr.classesPendingRestore(classNames)
    except Exception:
        return set()


def _captureResourceCheckpoint():
    """Capture a snapshot of current system memory for boot profiling."""
    mem = psutil.virtual_memory()
    return {
        "totalMemory": mem.total,
        "usedMemory": mem.used,
        "availableMemory": mem.available,
        "timestamp": str(datetime.now())
    }

def managerObjectInit(init):
    #Note: For objects instantiated using this Decorator, MUST USER KEYWORD ARGUMENTS NOT POSITIONAL, EX: (manager=mngObj, id='base64Id')
    @wraps(init)
    def new_init(self, *args, **keywordargs):
        managerObject.__init__(self, *args, **keywordargs)
        initSig = inspect.signature(self.__init__)
        passableKeywargs = {}
        for param in initSig.parameters:
            if param in keywordargs:
                passableKeywargs[param] = keywordargs[param]
        new_init = init(self, *args, **passableKeywargs)
    return new_init

#Defines a Decorator @managerObject, which allocates all variables and functions necessary for
#an object to be a the manager object to an Object Tree.
class managerObject:
    def __init__(self, *args, **keywordargs):
        #Adding on the necessary variables for a manager object, in the case they are not defined.
        self.complete = False
        if not 'manager' in keywordargs.keys():
            setattr(self, 'manager', None)
        if not 'hostSys' in keywordargs.keys():
            setattr(self, 'hostSys', None)
        if not 'hasServer' in keywordargs.keys():
            setattr(self, 'hasServer', False)
        if not 'hasDB' in keywordargs.keys():
            setattr(self, 'hasDB', False)
        self.objectStore = None
        if not 'objectTyping' in keywordargs.keys():
            setattr(self, 'objectTyping', [])
        #TODO Plan to phase out access through objectTyping which requires looping with ObjectTypingDict
        #which is accessible through the class as a key for each typing object. (Need to keep list for API)
        if not 'objectTypingDict' in keywordargs.keys():
            setattr(self, 'objectTypingDict', {})
        if not 'objectTree' in keywordargs.keys():
            #print('setting object tree')
            setattr(self, 'objectTree', None)
        #TODO Plan to add functionality for additional 'flattened' or table-styled
        #object tree dictionary, which have two layers, the class layer which
        #indicates a 'table' and then the Id-tuples.  These tables can only hold
        #object instances which have had all Id fields filled out completely.
        #FORMAT: {'objectType0':{'polariId0':instance0, 'polariId1':instance1}}
        if not 'objectTables' in keywordargs.keys():
            setattr(self, 'objectTables', {})
        if not 'managedFiles' in keywordargs.keys():
            setattr(self, 'managedFiles', [])
        if not 'id' in keywordargs.keys():
            setattr(self, 'id', None)
        if not 'db' in keywordargs.keys():
            setattr(self, 'db', None)
        if not 'polServer' in keywordargs.keys():
            setattr(self, 'polServer', None)
        if not 'subManagers' in keywordargs.keys():
            setattr(self, 'subManagers', [])
        if not 'idList' in keywordargs.keys():
            setattr(self, 'idList', [])
        if not 'branch' in keywordargs.keys():
            setattr(self, 'branch', self)
        #print(self.idList)
        #print('Assigning idList to ', self, '.')
        if not 'cloudIdList' in keywordargs.keys():
            setattr(self, 'cloudIdList', [])
        for name in keywordargs.keys():
            #print('In parameters, found attribute ', name, ' with value ', keywordargs[name])
            if(name=='manager' or name=='branch' or name=='id' or name=='objectTables' or name=='objectTree' or name=='managedFiles' or name=='id' or name=='db' or name=='idList' or name=='cloudIdList' or name == 'subManagers' or name == 'polServer' or name == 'hasServer' or name == 'hasDB' or name == 'hostSys'):
                setattr(self, name, keywordargs[name])
        self.primePolyTyping()
        self.complete = True
        # Boot resource profiling
        self.bootResourceBaseline = _captureResourceCheckpoint()
        self.bootResourcePostTree = None
        self.bootResourcePostDB = None
        self.isFreshBoot = False
        #new_init = init(self, *args, **keywordargs)
        self.makeObjectTree()
        if(self.id == None):
            self.makeUniqueIdentifier()
        if(self.hostSys == None):
            self.hostSys = isoSys(name="newLocalSys", manager=self)
        if(self.hasServer):
            print(f'[INIT] Creating polariServer...')
            self.polServer = polariServer(hostSystem=self.hostSys, manager=self)
            print(f'[INIT] polariServer created.')
        print(f'[INIT] hasDB={self.hasDB}, objectTypingDict has {len(self.objectTypingDict)} entries')
        #Analyzing everything in base of tree
        if(len(self.objectTypingDict) > 0):
            classKeys = list(self.objectTypingDict.keys())
            print(f'[INIT] Starting analysis of {len(classKeys)} types...')
            for idx, someClass in enumerate(classKeys):
                print(f'[INIT] Analyzing type {idx+1}/{len(classKeys)}: {someClass}', flush=True)
                typeToAnalyze = self.objectTypingDict[someClass]
                try:
                    typeToAnalyze.runAnalysis()
                    print(f'[INIT] Done analyzing: {someClass}', flush=True)
                except BaseException as e:
                    print(f'[Analysis] Error analyzing {someClass}: {type(e).__name__}: {e}', flush=True)
            print(f'[INIT] Analysis complete.', flush=True)
        # Build inheritance reverse index: for each class with _polariInheritsFrom,
        # register this child on each parent's inheritedByClasses list, and validate
        # that no circular inheritance exists.
        for someClass in list(self.objectTypingDict.keys()):
            typing = self.objectTypingDict[someClass]
            if typing.isMultiInheritanceClass:
                for parentClassName in typing.getInheritanceParentClassNames():
                    parentTyping = self.objectTypingDict.get(parentClassName)
                    if parentTyping is not None:
                        if someClass not in parentTyping.inheritedByClasses:
                            parentTyping.inheritedByClasses.append(someClass)
                    else:
                        print(f'[INIT] WARNING: {someClass} inherits from {parentClassName} but no typing found for it')
                try:
                    typing.validateInheritanceGraph()
                except ValueError as e:
                    print(f'[INIT] INHERITANCE ERROR: {e}', flush=True)
        self.bootResourcePostTree = _captureResourceCheckpoint()
        # After tree scaffolding and analysis, jumpstart DB if enabled
        print(f'[INIT] Pre-DB check: hasDB={self.hasDB}, db={self.db}', flush=True)
        # mlb-1: two-phase boot — Phase 0 stops HERE. The whole DB
        # phase (jumpstart/restore/seeds) runs post-listen in the
        # admission worker, core first then module-by-module.
        from polariApiServer.lazy_boot import lazy_boot_enabled
        if self.hasDB and lazy_boot_enabled() \
                and self.polServer is not None:
            print('[INIT] POLARI_LAZY_BOOT=on — DB/seed/restore '
                  'deferred to the admission worker (post-listen).',
                  flush=True)
        elif(self.hasDB):
            print(f'[INIT] Calling jumpstartDatabase()...', flush=True)
            try:
                self.jumpstartDatabase()
                print(f'[INIT] jumpstartDatabase() returned.', flush=True)
            except BaseException as e:
                print(f'[INIT] jumpstartDatabase() CRASHED: {type(e).__name__}: {e}', flush=True)
                import traceback
                traceback.print_exc()
            # Now that DB is initialized, create Definition tables and restore
            # saved instances. This must happen AFTER jumpstartDatabase() because
            # self.db is None during polariServer.__init__.
            if self.db is not None and self.polServer is not None:
                try:
                    self.polServer.ensureDefinitionTables()
                except BaseException as e:
                    print(f'[INIT] ensureDefinitionTables() CRASHED: {type(e).__name__}: {e}', flush=True)
                    import traceback
                    traceback.print_exc()
        else:
            print(f'[INIT] hasDB is False, skipping database.', flush=True)
        # After DB, attempt object storage connection if configured
        try:
            from config_loader import config as _cfg
            self.hasObjectStore = _cfg.get_bool('object_storage.enabled', False)
            print(f'[INIT] object_storage.enabled = {self.hasObjectStore} (tier: {_cfg.get_config_tier("object_storage.enabled")})', flush=True)
        except Exception as e:
            self.hasObjectStore = False
            print(f'[INIT] Failed to read object_storage.enabled: {e}', flush=True)
        if self.hasObjectStore:
            self.jumpstartObjectStore()
            # After object storage is connected, auto-register any .mbtiles
            # files as TileSourceDefinitions (polariServer method).
            if self.objectStore is not None and self.objectStore.connected and self.polServer is not None:
                try:
                    self.polServer._autoRegisterMbtilesSources()
                except Exception as e:
                    print(f'[INIT] Auto-register MBTiles failed: {e}', flush=True)
        else:
            print(f'[INIT] Object storage disabled, skipping.', flush=True)

    def jumpstartObjectStore(self):
        """Initialize object storage connection if configured."""
        if self.objectStore is not None:
            return
        try:
            from config_loader import config
            endpoint = config.get('object_storage.endpoint', 'pol-file-store:9000')
            access_key_env = config.get('object_storage.access_key_env', 'MINIO_ACCESS_KEY')
            secret_key_env = config.get('object_storage.secret_key_env', 'MINIO_SECRET_KEY')
            access_key = os.environ.get(access_key_env, '')
            secret_key = os.environ.get(secret_key_env, '')
            secure = config.get_bool('object_storage.secure', False)

            print(f'[ObjectStore] Config: endpoint={endpoint}, access_key_env={access_key_env}, '
                  f'secret_key_env={secret_key_env}, secure={secure}', flush=True)
            print(f'[ObjectStore] Credentials present: access_key={"yes" if access_key else "NO"}, '
                  f'secret_key={"yes" if secret_key else "NO"}', flush=True)

            if not access_key or not secret_key:
                print('[ObjectStore] No credentials configured, skipping', flush=True)
                return

            # Browser-reachable base for presigned URLs (upload/stream links
            # handed to a client) — the internal `endpoint` above is only
            # reachable from inside the Docker network. See video_api.py.
            public_url = os.environ.get('MINIO_PUBLIC_URL', '')
            public_endpoint, public_secure = '', None
            if public_url:
                from urllib.parse import urlparse
                parsed = urlparse(public_url)
                public_endpoint = parsed.netloc or parsed.path
                public_secure = parsed.scheme == 'https'

            from polariDBmanagement.managedObjectStore import managedObjectStore
            print(f'[ObjectStore] Attempting connection to {endpoint}...', flush=True)
            self.objectStore = managedObjectStore(
                endpoint=endpoint, access_key=access_key,
                secret_key=secret_key, secure=secure,
                public_endpoint=public_endpoint, public_secure=public_secure,
                manager=self
            )
            if self.objectStore.connected:
                print(f'[ObjectStore] Connected to {endpoint}, buckets: {self.objectStore.buckets}', flush=True)
            else:
                print(f'[ObjectStore] Failed to connect to {endpoint}', flush=True)
                self.objectStore = None
        except Exception as e:
            print(f'[ObjectStore] Error initializing: {e}', flush=True)
            import traceback
            traceback.print_exc()
            self.objectStore = None

    def jumpstartDatabase(self, skip_restore_tables=None):
        """Initialize database — restore from existing DB or create fresh.

        Called after tree scaffolding and analysis are complete.
        Uses the configured database path (config.yaml: application.database.sqlite.path)
        which defaults to ./data/ — this maps to a Docker volume for persistence.
        Detects if a .db file already exists on disk:
        - If yes: restores the object tree from stored data
        - If no: creates a fresh DB and populates tables from polyTyping

        skip_restore_tables (mlb-1): table names whose warm-boot row
        restore is DEFERRED — the admission worker restores them via
        restoreTables() when their module comes online.
        """
        if self.db is not None:
            print('[DB] Database already initialized')
            return

        # Read DB path from config, falling back to ./data/
        try:
            from config_loader import config
            configuredPath = config.get('database.sqlite.path', './data/polari.db')
        except Exception:
            configuredPath = './data/polari.db'

        # Extract directory and filename from configured path
        dbDir = os.path.dirname(os.path.abspath(configuredPath))
        dbName = self.__class__.__name__ + '_DB'

        # Ensure the data directory exists (it's a Docker volume mount point)
        os.makedirs(dbDir, exist_ok=True)

        # DATABASE_PATH used to be ignored, so existing deployments have
        # their .db files in ./data (the container layer) rather than in
        # the configured directory (the volume). Now that the env var is
        # honored, those instances would boot pointed at an empty volume
        # and come up FRESH — silently abandoning live data. Move it
        # across once, the first time we see that shape.
        from polariDBmanagement.legacy_data_dir import migrate_legacy_data_dir
        migrate_legacy_data_dir(dbDir,
                                log=lambda m: print(m, flush=True))

        # Existence is the adapter's call: a .db file for sqlite, a
        # non-empty schema for mariadb (database.type / DATABASE_TYPE).
        from polariDBmanagement.db_adapter import make_adapter
        bootAdapter = make_adapter(dbName=dbName, dbDir=dbDir)

        if bootAdapter.databaseExists():
            # Existing DB found — restore object tree from it
            print(f'[DB] Existing {bootAdapter.dialect} database found, restoring...')
            self.isFreshBoot = False
            self.restoreFromDatabase(dbName, dbDir,
                                     skip_tables=skip_restore_tables)
        else:
            # No DB — create fresh and jumpstart tables
            self.isFreshBoot = True
            print(f'[DB] Creating fresh {bootAdapter.dialect} database ({dbName})...')
            self.db = managedDatabase(name=dbName, manager=self)
            # Re-set manager after construction (managedFile.__init__ clears it)
            self.db.manager = self
            self.db.Path = dbDir
            self.db.extension = 'db'
            self.db.adapter.ensureDatabase()
            print(f'[DB] Created {self.db.adapter.dialect} database: {dbName}')
            tablesCreated = 0
            for someClass in self.objectTypingDict.keys():
                typeToAnalyze = self.objectTypingDict[someClass]
                if typeToAnalyze.polyTypedVarsDict:
                    try:
                        typeToAnalyze.makeTypedTableFromAnalysis()
                        tablesCreated += 1
                    except Exception as e:
                        print(f'[DB] Error creating typed table for {someClass}: {e}')
                elif typeToAnalyze.polariSourceFile is not None:
                    try:
                        typeToAnalyze.makeGeneralizedTable()
                        tablesCreated += 1
                    except Exception as e:
                        print(f'[DB] Skipping generalized table for {someClass}: {e}')
            print(f'[DB] Database jumpstarted with {len(self.db.tables)} tables ({tablesCreated} created)')
            self.bootResourcePostDB = _captureResourceCheckpoint()

    def restoreFromDatabase(self, dbName, dbPath, skip_tables=None):
        """Restore object tree from an existing SQLite database.

        Loads all tables, creates instances from stored data,
        and reconstructs the tree using _branch_path column.

        Args:
            dbName: Database file name (without .db extension)
            dbPath: Directory path containing the .db file
            skip_tables: table names to DEFER (mlb-1 lazy boot) —
                restored later via restoreTables() at module admission
        """
        # 1. Connect to existing DB and load table list
        self.db = managedDatabase(name=dbName, manager=self)
        # Re-set manager after construction (managedFile.__init__ clears it)
        self.db.manager = self
        self.db.Path = dbPath
        self.db.loadDB_byFile(dbPath)

        # §66 addendum 6: this is a WARM boot — there are persisted rows on
        # disk that this process has not read yet. From here until each class
        # is restored, a flush must not rewrite that class's table.
        self.armRestoreTracking()

        print(f'[DB] Found {len(self.db.tables)} tables: {self.db.tables}')

        # Restore dynamic class definitions BEFORE instance restore
        # so their tables are recognized as known classes
        dbFilePath = os.path.join(dbPath, dbName + '.db')
        try:
            from polariApiServer.createClassAPI import createClassAPI
            createClassAPI.restoreDynamicClasses(self, dbFilePath)
            # Register CRUDE endpoints for restored dynamic classes
            if hasattr(self, 'dynamicClasses') and self.polServer is not None:
                for dynClassName in self.dynamicClasses:
                    try:
                        self.polServer.registerCRUDEforObjectType(dynClassName)
                    except Exception:
                        pass
        except Exception as e:
            print(f'[DB] Error restoring dynamic classes: {e}')

        skip = set(skip_tables or ())
        tables = []
        deferred = 0
        for tableName in self.db.tables:
            # loadDB_byFile returns tuples like ('tableName',) — extract string
            tName = tableName[0] if isinstance(tableName, tuple) else tableName
            if tName in skip:
                deferred += 1
                continue
            tables.append(tName)
        if deferred:
            print(f'[DB] Deferred restore of {deferred} module-owned '
                  'tables (lazy boot — restored at admission). Until each '
                  'one is restored a persist will NOT rewrite it '
                  '(§66 addendum 6)',
                  flush=True)
        self._restoreTableRows(tables)

    def restoreTables(self, only_tables):
        """mlb-1: restore rows for SPECIFIC tables after boot — the
        admission worker's per-module warm-boot restore. No-op on a
        fresh DB (nothing to restore) or when the DB is absent."""
        if self.db is None or not only_tables:
            return
        known = set()
        for tableName in self.db.tables:
            tName = tableName[0] if isinstance(tableName, tuple) \
                else tableName
            known.add(tName)
        self._restoreTableRows(
            [t for t in only_tables if t in known])

    def _restoreTableRows(self, tables):
        """The per-table instance-restore loop shared by full boot
        restore and per-module admission restore."""
        import json as jsonLib

        # Identify seed instance IDs to skip during restore
        seedDbIds = self.identifySeedDBIds()

        # 2. Load instances from each table
        restoredInstances = []  # list of (instance, branchPath)
        totalSeedSkips = 0

        for tName in tables:
            # Skip variant side tables
            if '_variant' in tName:
                continue
            # …and the persist bookkeeping table (§51 addendum 2) —
            # it holds no objects, only "is a flush in flight".
            if tName == 'polari_persist_state':
                continue

            # Check if this table maps to a known class
            if tName not in self.objectTypingDict:
                # §66 addendum 6: NOT marked restored. This is how a
                # definition class looks here — registered after this pass —
                # and its rows are read later by
                # `polariServer._restoreDefinitionInstances`. A flush before
                # that would write a half-booted tree over them.
                print(f'[DB] Skipping unknown table: {tName}')
                continue

            polyTypedObj = self.objectTypingDict[tName]

            # A DECISION, not a gap (2026-10-18): the server object is a RUNTIME SINGLETON — the process that is booting IS the server. Each boot
            # persisted another polariServer row, and restoring them re-ran the WHOLE server construction once per old row (DefInit of 815
            # classes, the API profiler …): measured on the econ-core test node, 28 stale rows = ≈34 of a 51-minute boot, growing by one boot
            # each redeploy. Their rows stay on disk untouched; they are simply never re-constructed.
            if tName in RUNTIME_SINGLETON_CLASSES:
                _managerNoteRestored(self, tName)
                try:
                    _n = len(self.db.getAllInTable(tName)[1])
                except Exception:
                    _n = '?'
                print(f'[DB] Skipping {tName}: a runtime singleton (the booting process is the server) - {_n} stored row(s) left on disk, not re-constructed', flush=True)
                continue

            try:
                columnNames, dataTuples = self.db.getAllInTable(tName)
            except Exception as e:
                # left un-restored on purpose (§66 addendum 6): a table we
                # could not read is a table we must not overwrite.
                print(f'[DB] Error reading table {tName}: {e}')
                continue

            if not dataTuples:
                _managerNoteRestored(self, tName)  # nothing on disk to lose
                continue

            # Get seed IDs to skip for this class (rows matching runtime instances)
            seedIdsForClass = seedDbIds.get(tName, set())

            # Get class constructor
            try:
                CreateMethod = polyTypedObj.getCreateMethod()
            except Exception as e:
                print(f'[DB] Cannot get constructor for {tName}: {e}')
                continue

            # Inspect constructor to find required args and skip non-restorable classes
            import inspect
            try:
                sig = inspect.signature(CreateMethod)
            except (ValueError, TypeError):
                sig = None
            # Check if constructor requires args we can't supply from DB
            if sig is not None:
                nonRestorableArgs = set()
                for paramName, param in sig.parameters.items():
                    if paramName == 'self':
                        continue
                    if param.default is inspect.Parameter.empty and param.kind not in (
                        inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD
                    ):
                        # Required positional/keyword arg — check if it's in DB columns or is 'manager'
                        if paramName != 'manager' and paramName not in columnNames:
                            nonRestorableArgs.add(paramName)
                if nonRestorableArgs:
                    # A DECISION, not a gap: this class is re-created at
                    # runtime, so its table is the runtime's to rewrite.
                    _managerNoteRestored(self, tName)
                    print(f'[DB] Skipping {tName}: constructor requires {nonRestorableArgs} (not in DB, re-created at runtime)', flush=True)
                    continue

            # a number kept in a TEXT column (its field's default is None) comes back as text: a number again
            from polariDataTyping.restored_numbers import numbers_back
            dataTuples = numbers_back(CreateMethod, columnNames, dataTuples)

            # Find column indices for branch path and identifier
            branchPathIdx = columnNames.index('_branch_path') if '_branch_path' in columnNames else None
            idIdx = None
            idVarName = None
            for idVar in polyTypedObj.identifiers:
                if idVar in columnNames:
                    idIdx = columnNames.index(idVar)
                    idVarName = idVar
                    break

            restoreCount = len(dataTuples) - len(seedIdsForClass)
            if seedIdsForClass:
                print(f'[DB] {tName}: {len(dataTuples)} rows, skipping {len(seedIdsForClass)} seeds, restoring {restoreCount}', flush=True)
            elif restoreCount > 0:
                print(f'[DB] Restoring {restoreCount} instances of {tName}', flush=True)

            for row in dataTuples:
                # Skip seed instances (matching runtime-created instances)
                if idIdx is not None and row[idIdx] in seedIdsForClass:
                    totalSeedSkips += 1
                    continue

                # Extract branch path
                branchPath = None
                if branchPathIdx is not None and row[branchPathIdx]:
                    try:
                        branchPath = jsonLib.loads(row[branchPathIdx])
                    except (jsonLib.JSONDecodeError, TypeError):
                        pass

                # Build kwargs for constructor from DB data
                initKwargs = {'manager': self}
                if idIdx is not None and row[idIdx] is not None:
                    initKwargs[idVarName] = row[idIdx]
                # Supply other required positional args from DB row if available
                if sig is not None:
                    for paramName, param in sig.parameters.items():
                        if paramName in ('self', 'manager') or paramName in initKwargs:
                            continue
                        if param.default is inspect.Parameter.empty and param.kind not in (
                            inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD
                        ):
                            if paramName in columnNames:
                                colIdx = columnNames.index(paramName)
                                initKwargs[paramName] = row[colIdx]

                # Create instance
                try:
                    instance = CreateMethod(**initKwargs)
                except Exception as e:
                    print(f'[DB] Error creating {tName} instance: {e}', flush=True)
                    continue

                # Set remaining attributes via direct setattr (bypass tree logic)
                for i, colName in enumerate(columnNames):
                    if colName == '_branch_path':
                        continue
                    if colName in initKwargs:
                        continue  # Already set via constructor

                    value = row[i]
                    if value is not None:
                        # Deserialize compound types if needed
                        value = polyTypedObj.deserializeColumnValue(colName, value)

                    try:
                        object.__setattr__(instance, colName, value)
                    except Exception:
                        pass  # Skip attributes that can't be set directly

                restoredInstances.append((instance, branchPath))

            # §66 addendum 6: every persisted row of this class has now been
            # read back into the process — a flush may rewrite the table.
            _managerNoteRestored(self, tName)

        # 3. Confirm registration — instances were already registered in
        # objectTables by treeObjectInit during CreateMethod() above.
        # Count how many actually made it in.
        registeredCount = 0
        for instance, branchPath in restoredInstances:
            key = instance.__class__.__name__
            if key in self.objectTables and hasattr(instance, 'id') and instance.id in self.objectTables.get(key, {}):
                registeredCount += 1

        print(f'[DB] Restored {len(restoredInstances)} instances ({totalSeedSkips} seeds skipped), {registeredCount} registered in objectTables', flush=True)

    # ------------------------------------------------------------------
    # §51 addendum 3 — TOMBSTONES and a mutation GENERATION.
    #
    # persistTree snapshots objectTables at the top and writes that
    # snapshot tens of seconds later, and the write is DELETE+REPLACE.
    # A row deleted in between was therefore RESURRECTED by the flush —
    # the snapshot still held it. Observed live twice.
    #
    # Every removal now leaves a tombstone (className, instanceId), and
    # at WRITE time — after serialization, just before the transaction —
    # any prepared row carrying a tombstoned key is DROPPED. Only the
    # tombstones actually honoured are cleared, so a delete that lands
    # during the write itself survives to the next flush.
    #
    # A tombstone alone is not enough: an id could be deleted and then
    # re-created before the write. So a row is dropped only when it is
    # tombstoned AND still absent from the LIVE objectTables — the live
    # table is the truth, the tombstone only says where to look.
    # ------------------------------------------------------------------
    def mergeGovernedClasses(self):
        """The class names the §66e DEFINITION MERGE governs — every class in
        `polariServer.defClassList` — filled in where those classes are
        registered (`polariServer.__init__`, and again per scope in
        `ensureDefinitionTables`, which is what keeps live-admitted classes in).

        §66 addendum 5 (D2). Two restore paths walk the same tables: this
        module's `_restoreTableRows` and the server's `_restoreDefinitionInstances`.
        They had two different ideas of "this row is already here" —
        `identifySeedDBIds`'s property FINGERPRINT, and the merge's id/name
        rule. The fingerprint drops a persisted row that merely RESEMBLES a
        live one, so a row that has DIVERGED from its boot-time twin (a person's
        `confirmed` ruling beside the observer's `suggested` guess) is dropped
        as if it were a re-created seed. Where the merge runs it puts the row
        back; where it does not — a module whose admission died between
        `restoreTables()` and `ensureDefinitionTables()`, which D1's crash did
        four times on `polari-lean` — the ruling is simply gone, and the next
        persist writes the half-booted tree over it.

        So for these classes ONE rule governs both paths: restore by id, and let
        the name-merge fold the boot-time twin (persisted wins every field,
        counters summed, the twin tombstoned). Classes the merge does NOT govern
        keep the fingerprint exactly as it was — a pure seed whose code
        definition changed must still lose to the code, and only the merge knows
        how to make that call by name.

        Kept in `__dict__` directly so it never becomes a persisted/typed
        attribute of the manager (the `_persistState` idiom)."""
        return self.__dict__.setdefault('mergeRestoredClasses', set())

    # ------------------------------------------------------------------
    # §66 addendum 6 — A PERSIST NEVER WRITES A CLASS IT HAS NOT READ BACK.
    #
    # `persistTree` is DELETE+REPLACE per class: it rewrites a table from
    # whatever `objectTables` holds. That is correct once the tree IS the
    # tree, and catastrophic before. Live on `polari-lean` 2026-09-19: the
    # swarm's anonymous health probe hits `/api/health` seconds into a boot,
    # ct-9's inbound middleware writes ONE `suggested` InboundPolicy row and
    # schedules the 3-second debounce persist — and that persist ran BEFORE
    # the security module's admission restored the table. The flush wrote its
    # single boot-time row over the two rows the DB held, a person's
    # `confirmed` ruling among them. The restore that came afterwards read
    # what was left (`[DB] Restoring 1 instances of InboundPolicy` for a table
    # that had two at shutdown) and had nothing to merge. §66e made restore
    # able to run beside an observer; this makes the PERSIST wait for it.
    #
    # `OutboundPolicy` did not lose its ruling in the same restart only
    # because nothing wrapped sends before that restore — the hazard is the
    # write ordering, not the class.
    #
    # Tracking is armed ONLY on a warm boot (`restoreFromDatabase`). A fresh
    # database has nothing persisted to protect, and a manager double in a
    # selftest never arms it — both behave exactly as they did before.
    # ------------------------------------------------------------------
    def restoredClasses(self):
        """Class names whose persisted rows this process HAS read back, by
        either restore path. `__dict__` for the `_persistState` reason."""
        return self.__dict__.setdefault('restoredClassNames', set())

    def noteClassRestored(self, className):
        """This class's persisted rows have been considered — restored,
        deliberately declined, or provably absent. Never raises."""
        try:
            self.restoredClasses().add(str(className))
        except Exception:
            pass
        return True

    def armRestoreTracking(self):
        """A warm boot is underway: from here on a persist checks before it
        rewrites a table. Called by `restoreFromDatabase` and nowhere else."""
        self.__dict__['restoreTrackingOn'] = True
        return True

    def restoreTrackingArmed(self):
        return bool(self.__dict__.get('restoreTrackingOn'))

    def classesPendingRestore(self, classNames=None):
        """Of `classNames` (default: everything in `objectTables`), those whose
        DB table still holds rows this process has never read.

        A class is cleared the moment its table is known to be EMPTY — there is
        nothing to overwrite — so the only names that stay in the answer are
        the ones a flush would really destroy. A table that cannot be read at
        all stays pending: not knowing what is on disk is not a licence to
        replace it."""
        if not self.restoreTrackingArmed() or self.db is None:
            return set()
        names = list(classNames if classNames is not None
                     else list(self.objectTables.keys()))
        restored = self.restoredClasses()
        pending = set()
        for className in names:
            if className in restored:
                continue
            try:
                if className not in self.db.tables:
                    self.noteClassRestored(className)
                    continue
            except Exception:
                continue
            try:
                _columns, rows = self.db.getAllInTable(className)
            except Exception as exc:
                print(f'[DB] {className}: cannot read the persisted table to '
                      f'tell whether its restore is still owed ({exc}) — '
                      f'treating it as NOT restored (§66 addendum 6)',
                      flush=True)
                pending.add(className)
                continue
            if rows:
                pending.add(className)
            else:
                self.noteClassRestored(className)
        return pending

    def _persistState(self):
        """Lazily-created bookkeeping. Kept in __dict__ directly so it
        never becomes a persisted/typed attribute of the manager."""
        d = self.__dict__
        if 'persistLock' not in d:
            d['persistLock'] = threading.Lock()
        if 'deletedSinceSnapshot' not in d:
            d['deletedSinceSnapshot'] = set()
        if 'persistGeneration' not in d:
            d['persistGeneration'] = 0
        return d

    # ct-1 (CAUSAL_TRACE_OBJECT_FLOW_DESIGN.md §3) — the CREATE and DELETE seams of the effect journal.
    # Guarded by the same module-level flag `treeObject.__setattr__` reads, so an instance with nothing armed
    # pays ONE global read per create/delete. The recorder never raises and is a no-op when the chain is not
    # traced; `touch` is what makes a chain traced when the class IS the target.
    def _traceEffect(self, className, instanceId, verb):
        if not _otd._TRACE_ARMED:
            return
        try:
            from security.custom.security_trace import record_effect, touch
            if className == _otd._TRACE_CLASS:
                touch(self, className, verb)
            record_effect(self, className, instanceId, verb)
        except Exception:
            pass

    def noteTreeMutation(self, className=None, instanceId=None):
        """Record that the tree changed. A create/update also CANCELS a
        tombstone for the same key — an id that came back is live."""
        d = self._persistState()
        with d['persistLock']:
            d['persistGeneration'] += 1
            if className is not None and instanceId is not None:
                d['deletedSinceSnapshot'].discard((className, instanceId))
            gen = d['persistGeneration']
        self._traceEffect(className, instanceId, 'create')
        return gen

    def noteTreeDeletion(self, className, instanceId):
        """Record a removal. This is the tombstone the flush honours."""
        d = self._persistState()
        with d['persistLock']:
            d['persistGeneration'] += 1
            d['deletedSinceSnapshot'].add((className, instanceId))
            gen = d['persistGeneration']
        self._traceEffect(className, instanceId, 'delete')
        return gen

    def _traceDeleteCascade(self, className, nodePolariId, instancesDeleted, migratedInstances):
        """ct-1: `deleteTreeNode` already computes the whole cascade (`instancesDeleted`, `migratedInstances`);
        each one becomes a journal row under the SAME cause as the delete that started it (design §3). The node
        the caller asked for is already journaled by `noteTreeDeletion` and is not repeated here."""
        if not _otd._TRACE_ARMED:
            return
        try:
            from security.custom.security_trace import record_effect
            for inst in (instancesDeleted or []):
                ident = str(getattr(inst, 'id', inst) or '')
                if ident and ident != str(nodePolariId):
                    record_effect(self, getattr(inst, '__class__', type(inst)).__name__
                                  if not isinstance(inst, str) else className, ident, 'delete')
            for inst in (migratedInstances or []):
                ident = str(getattr(inst, 'id', inst) or '')
                if ident:
                    record_effect(self, getattr(inst, '__class__', type(inst)).__name__
                                  if not isinstance(inst, str) else className, ident, 'migrate')
        except Exception:
            pass

    def treeGeneration(self):
        """The current mutation generation — a flush compares the value
        it started from with this one to say whether the tree moved
        under it."""
        return self._persistState()['persistGeneration']

    def currentTombstones(self):
        d = self._persistState()
        with d['persistLock']:
            return set(d['deletedSinceSnapshot'])

    def clearTombstones(self, honoured):
        """Drop ONLY the tombstones this flush acted on. A python set and
        a sqlite transaction cannot commit together, so the order is the
        conservative one: filter, COMMIT, then clear. A crash in between
        leaves the tombstone up and the next flush drops the row again."""
        d = self._persistState()
        with d['persistLock']:
            d['deletedSinceSnapshot'] -= set(honoured)
            return len(d['deletedSinceSnapshot'])

    def settledTombstones(self, tombs, rewrittenClasses):
        """Tombstones a flush has SETTLED — its class table was rewritten
        whole this flush, so the row is provably not on disk any more,
        whether we dropped it or the snapshot never held it.

        Without this the set only ever grows: a delete that lands BEFORE
        the snapshot is never "honoured" (there was nothing to drop) and
        its tombstone would stand for the life of the process. Seen on
        the live stack as `1 tombstones still up` after a clean delete.

        Only the tombstones passed in are considered, so a delete that
        arrived DURING the write is untouched and the next flush honours
        it. A key that has come back in the live table is left alone —
        the create already cancelled it, and if it has not, the row is
        live and the tombstone must not be acted on."""
        settled = set()
        for className, instanceId in (tombs or ()):
            if className not in rewrittenClasses:
                continue
            try:
                if instanceId in self.objectTables.get(className, {}):
                    continue
            except Exception:
                pass
            settled.add((className, instanceId))
        return settled

    def rowIsTombstoned(self, tombs, className, instanceId):
        """True when this row must NOT be written: deleted since the
        snapshot and still gone from the live table."""
        if not tombs or (className, instanceId) not in tombs:
            return False
        try:
            return instanceId not in self.objectTables.get(className, {})
        except Exception:
            return True

    def _dropTombstonedRows(self, prepared, tombs):
        """Filter prepared batches. Returns (prepared, honoured).

        `prepared` is [(className, allCols, rows, module)]. Rows are
        plain value tuples, so the id is found by position in allCols —
        a class with no `id` column cannot be filtered and is left
        alone (reported by the caller, never silently dropped)."""
        if not tombs:
            return prepared, set()
        honoured = set()
        out = []
        for className, allCols, rows, module in prepared:
            try:
                idx = list(allCols).index('id')
            except ValueError:
                out.append((className, allCols, rows, module))
                continue
            kept = []
            for row in rows:
                instanceId = row[idx] if idx < len(row) else None
                if self.rowIsTombstoned(tombs, className, instanceId):
                    honoured.add((className, instanceId))
                    continue
                kept.append(row)
            out.append((className, allCols, kept, module))
        return out, honoured

    def buildTreePathIndex(self):
        """ONE depth-first walk of the object tree, indexed by node key.

        §51 addendum 3 — the serialization hot spot. `serializeTreePath`
        calls `getTuplePathInObjTree` once PER ROW, and that is a full
        depth-first search of the WHOLE tree in which `getBranchNode`
        re-walks from the root at every step. ~96 % of rows are not in
        the tree at all, so those searches never short-circuit: measured
        42 297 210 recursive calls for 10 870 rows against a 3 900-node
        tree — 99.7 % of a 40-100 s flush. The tree does not change while
        the flush serializes, so walk it once.

        Returns {(className, identifiers): [(thirdElement, path), ...]}
        in the exact order getTuplePathInObjTree would have checked the
        nodes. The value is a LIST because one (class, identifiers) pair
        can sit at several places in the tree, and the original returns
        the first occurrence that is either a duplicate pointer (whose
        stored path it hands back) or the very instance asked about,
        walking PAST any other match. Keeping the list preserves that
        decision exactly instead of guessing which occurrence wins.
        """
        index = {}
        tree = getattr(self, 'objectTree', None)
        if not isinstance(tree, dict):
            return index

        def walk(node, path):
            if not isinstance(node, dict):
                return
            keys = list(node.keys())
            # every child of this node is CHECKED before any subtree is
            # descended into — that is the original's search order
            for branchTuple in keys:
                if not isinstance(branchTuple, tuple) or len(branchTuple) < 3:
                    continue
                third = branchTuple[2]
                found = third if type(third) is tuple else path + [branchTuple]
                try:
                    index.setdefault((branchTuple[0], branchTuple[1]),
                                     []).append((third, found))
                except TypeError:
                    # an unhashable identifier set — skip it here; the
                    # lookup falls back to the live search for that key
                    continue
            for branchTuple in keys:
                walk(node.get(branchTuple), path + [branchTuple])

        walk(tree, [])
        return index

    def treePathFromIndex(self, index, instanceTuple):
        """getTuplePathInObjTree's answer, read out of the index."""
        if index is None:
            return self.getTuplePathInObjTree(instanceTuple)
        try:
            entries = index.get((instanceTuple[0], instanceTuple[1]))
        except TypeError:
            # unhashable identifiers: pay for the real search, honestly
            return self.getTuplePathInObjTree(instanceTuple)
        if not entries:
            return None
        for third, path in entries:
            if type(third) is tuple:
                return third
            if third is instanceTuple[2] or third == instanceTuple[2]:
                return path
        return None

    def persistTree(self, progress=None):
        """Save all instances from objectTables into the database.

        mlb-5b: MODULE-ORDERED, CLASS-BATCHED. Classes group by their
        owning module (core first, then feature modules in dependency
        order) and each class flushes as ONE transaction
        (saveClassBatch: DELETE + executemany REPLACE) instead of one
        connect/commit/fsync per row — the 2758s flush measured on
        isle-core was the per-row path. A class whose batch fails
        falls back to the row-by-row path (which carries the
        schema-stability OOPS adaptation) — never silent loss.

        progress: optional callback({module, className, rows,
        batched, classesDone, classesTotal, rowsDone}) after each
        class — the quiesce status streams these so a flush is
        observable piece by piece.
        """
        if self.db is None:
            print('[DB] Cannot persist tree — no database initialized.', flush=True)
            return
        # §51 addendum 2 — BOOT SAFETY. Two processes share one sqlite
        # file during a rolling update. If ANOTHER process is mid-flush,
        # whatever this process read is at best equally old and at worst
        # a partial reading of that very flush; writing it back is how
        # rows died. Decline, honestly and loudly. Our own pid never
        # blocks us, and an abandoned marker ages out.
        if hasattr(self.db, 'persistInProgress'):
            try:
                inFlight = self.db.persistInProgress()
            except Exception:
                inFlight = None
            if inFlight:
                print(f'[DB] Persist DECLINED — pid {inFlight.get("pid")} '
                      f'on {inFlight.get("host")} is flushing this file '
                      f'(started {inFlight.get("started_at")}). Writing '
                      f'this tree back could overwrite newer rows with '
                      f'an older reading.', flush=True)
                return
        savedCount = 0
        skippedCount = 0
        errorCount = 0
        fallbackClasses = []
        # snapshot both levels: saves can CREATE rows mid-iteration
        # (schema-stability profiles/events are treeObjects born
        # inside saveInstanceInDB hooks)
        snapshotGeneration = _managerGeneration(self)
        tables = {name: dict(instances) for name, instances
                  in list(self.objectTables.items())}
        # ---- group classes by owning module ----
        from polariApiServer.module_gating import CORE_PACKAGES
        groups = {}
        # §66 addendum 6 — a class whose persisted rows this process has not
        # read back yet is NOT ours to rewrite. See noteClassRestored().
        pendingRestore = _managerPendingRestore(self, list(tables))
        unrestoredRows = 0
        for className, instancesDict in tables.items():
            if className not in self.db.tables:
                skippedCount += len(instancesDict)
                continue
            if className in pendingRestore:
                unrestoredRows += len(instancesDict)
                continue
            module = ''
            sample = next(iter(instancesDict.values()), None)
            if sample is not None:
                module = (type(sample).__module__ or '').split('.')[0]
            if not module or module in CORE_PACKAGES:
                module = '(core)'
            groups.setdefault(module, []).append(className)
        if pendingRestore:
            print(f'[DB] Persist HELD BACK for {len(pendingRestore)} classes '
                  f'whose persisted rows this process has not restored yet '
                  f'({sorted(pendingRestore)[:8]}{"…" if len(pendingRestore) > 8 else ""}) '
                  f'— {unrestoredRows} boot-time row(s) stay in memory rather '
                  f'than overwriting the database (§66 addendum 6). They '
                  f'persist on the first flush after their restore.',
                  flush=True)
        feature_mods = sorted(m for m in groups if m != '(core)')
        try:
            from moduleService.module_boot_records import (
                dependency_order,
            )
            ordered = dependency_order(feature_mods)
            if ordered.get('ok'):
                feature_mods = ordered['order']
        except Exception:
            pass
        module_order = (['(core)'] if '(core)' in groups else []) \
            + feature_mods
        classesTotal = sum(len(v) for v in groups.values())
        classesDone = 0
        # ---- flush the whole tree in ONE transaction, when the DB
        # ---- layer supports it (§51 addendum 2). Falls through to the
        # ---- historical per-class path for any db double that does not.
        if hasattr(self.db, 'writePreparedBatches'):
            return self._persistTreeAtomic(tables, groups, module_order,
                                           classesTotal, skippedCount,
                                           progress, snapshotGeneration)
        # ---- legacy: one transaction per class, module by module ----
        # §51 addendum 3 applies here too: this path commits per class,
        # so a row deleted since the snapshot must be dropped before the
        # class is rewritten or the DELETE+REPLACE resurrects it.
        tombs = _managerTombstones(self)
        honoured = set()
        rewritten = set()
        treePathIndex = _managerTreePathIndex(self)
        for module in module_order:
            for className in sorted(groups[module]):
                rewritten.add(className)
                instances = []
                for instanceId, instance in tables[className].items():
                    if _managerIsTombstoned(self, tombs, className,
                                            instanceId):
                        honoured.add((className, instanceId))
                        continue
                    instances.append(instance)
                ok, rows, err = _withTreePathIndex(
                    self.db.saveClassBatch, className, instances,
                    treePathIndex=treePathIndex)
                if ok:
                    savedCount += rows
                else:
                    # Fallback: the row-by-row path adapts schema
                    # mismatches (OOPS) that a batch cannot.
                    fallbackClasses.append(className)
                    self.db.deleteAllFromTable(className)
                    for instanceId, instance in tables[
                            className].items():
                        if _managerIsTombstoned(self, tombs, className,
                                                instanceId):
                            honoured.add((className, instanceId))
                            continue
                        try:
                            self.db.saveInstanceInDB(instance)
                            savedCount += 1
                        except Exception as e:
                            errorCount += 1
                            print(f'[DB] Error saving {className}'
                                  f'(id={instanceId}): {e}',
                                  flush=True)
                classesDone += 1
                if progress is not None:
                    try:
                        progress({
                            'module': module,
                            'className': className,
                            'rows': rows if ok else len(instances),
                            'batched': ok,
                            'batchError': err,
                            'classesDone': classesDone,
                            'classesTotal': classesTotal,
                            'rowsDone': savedCount,
                        })
                    except Exception:
                        pass
        _managerClearTombstones(self, honoured, tombs, rewritten)
        note = (f'; {len(fallbackClasses)} classes fell back to '
                f'row-by-row: {fallbackClasses[:5]}'
                if fallbackClasses else '')
        tombNote = (f', {len(honoured)} deleted-since-snapshot rows '
                    f'dropped' if honoured else '')
        print(f'[DB] Persisted {savedCount} instances to database '
              f'({classesDone} class batches, {skippedCount} skipped '
              f'— no table, {errorCount} errors{note}{tombNote})',
              flush=True)

    def _persistTreeAtomic(self, tables, groups, module_order,
                           classesTotal, skippedCount, progress,
                           snapshotGeneration=None):
        """The whole tree in ONE transaction (§51 addendum 2).

        Three phases, and the order of them IS the fix:

          1. SERIALIZE every class outside any transaction. This is the
             slow part (row building, tree-path serialization) — tens of
             seconds on a full instance — and it holds no lock.
          2. Publish the `polari_persist_state` marker (its own tiny
             committed write) so another process can see a flush is in
             flight, then write every class inside ONE transaction and
             commit. A reader sees the whole old tree or the whole new
             tree; the window is the write, not the serialization.
          3. Clear the marker, then retry any class the batch refused
             through the row-by-row path — which carries the
             schema-stability OOPS adaptation and cannot run inside our
             transaction (it opens its own connections).

        §51 addendum 3 adds two things to phase 1/2: the tree-path index
        is built ONCE for the whole flush instead of a full tree search
        per row, and every prepared row is re-checked against the
        tombstone set immediately before the write, so a delete that
        landed DURING serialization is not undone by this flush.
        """
        t0 = time.time()
        savedCount = 0
        errorCount = 0
        classesDone = 0
        prepared = []
        prepFailed = {}
        treePathIndex = _managerTreePathIndex(self)
        indexSeconds = time.time() - t0
        for module in module_order:
            for className in sorted(groups[module]):
                instances = list(tables[className].values())
                ok, payload, err = _withTreePathIndex(
                    self.db.prepareClassBatch, className, instances,
                    treePathIndex=treePathIndex)
                if ok:
                    allCols, rows = payload
                    prepared.append((className, allCols, rows, module))
                else:
                    prepFailed[className] = err
        prepSeconds = time.time() - t0

        # ---- §51 addendum 3: anything deleted while we serialized must
        # ---- NOT be written back. Filter now, clear only what we
        # ---- honour, and only after the COMMIT.
        tombs = _managerTombstones(self)
        prepared, honoured = _managerDropTombstoned(self, prepared, tombs)
        endGeneration = _managerGeneration(self)

        self.db.ensurePersistStateTable()
        self.db.markPersistStarted()
        # The marker stays up until EVERYTHING (transaction AND any
        # row-by-row fallback) is done — the fallback is exactly the
        # non-atomic stretch another process must not read and write
        # back. The finally clears it even if we die on the way.
        ok = False
        failed = {}
        fallbackClasses = []
        writeSeconds = 0.0
        try:
            tWrite = time.time()
            ok, written, failed, rowsWritten = \
                self.db.writePreparedBatches(
                    [(c, cols, rows) for c, cols, rows, _m in prepared])
            writeSeconds = time.time() - tWrite

            if ok:
                savedCount = rowsWritten
                fallbackClasses = sorted(failed)
            else:
                # The transaction itself never landed — nothing was
                # written, so every class goes down the row-by-row path
                # rather than being silently skipped.
                print(f'[DB] Tree transaction FAILED ({failed}) — '
                      f'falling back to the per-class path', flush=True)
                fallbackClasses = [c for c, _cols, _rows, _m in prepared]
            fallbackClasses += sorted(prepFailed)

            for className in fallbackClasses:
                try:
                    self.db.deleteAllFromTable(className)
                except Exception as e:
                    print(f'[DB] Fallback clear of {className} failed: '
                          f'{e}', flush=True)
                for instanceId, instance in tables.get(className,
                                                       {}).items():
                    if _managerIsTombstoned(self, tombs, className,
                                            instanceId):
                        honoured.add((className, instanceId))
                        continue
                    try:
                        self.db.saveInstanceInDB(instance)
                        savedCount += 1
                    except Exception as e:
                        errorCount += 1
                        print(f'[DB] Error saving {className}'
                              f'(id={instanceId}): {e}', flush=True)
        finally:
            self.db.markPersistFinished(classes=len(prepared),
                                        rows=savedCount)

        if progress is not None:
            for className, _cols, rows, module in prepared:
                classesDone += 1
                try:
                    progress({
                        'module': module,
                        'className': className,
                        'rows': len(rows),
                        'batched': className not in fallbackClasses,
                        'batchError': failed.get(className, '')
                        if ok else 'tree transaction failed',
                        'classesDone': classesDone,
                        'classesTotal': classesTotal,
                        'rowsDone': savedCount,
                    })
                except Exception:
                    pass

        # Only NOW — the rows are committed — do the tombstones go. A
        # delete that landed during the write is still in the set and
        # will be honoured by the next flush.
        rewritten = set(written if ok else ()) | set(fallbackClasses)
        remaining = _managerClearTombstones(self, honoured, tombs,
                                            rewritten)

        note = (f'; {len(fallbackClasses)} classes fell back to '
                f'row-by-row: {fallbackClasses[:5]}'
                if fallbackClasses else '')
        tombNote = ''
        if honoured or remaining:
            tombNote = (f', {len(honoured)} rows deleted since the '
                        f'snapshot were dropped, {remaining} tombstones '
                        f'still up')
        moved = ''
        if snapshotGeneration is not None \
                and endGeneration != snapshotGeneration:
            moved = (f', tree moved under the flush: generation '
                     f'{snapshotGeneration} -> {endGeneration}')
        print(f'[DB] Persisted {savedCount} instances to database in ONE '
              f'transaction ({len(prepared)} classes, {skippedCount} '
              f'skipped — no table, {errorCount} errors{note}'
              f'{tombNote}{moved}) — tree-path index '
              f'{indexSeconds:.2f}s, serialize {prepSeconds:.2f}s, '
              f'write+commit {writeSeconds:.2f}s (the window a reader '
              f'could see a partial tree)', flush=True)

    def identifySeedDBIds(self):
        """Identify DB rows that match runtime seed instances by property fingerprinting.

        Compares each DB row's non-ID properties against runtime instances. DB rows
        matching a runtime instance on >=60% of comparable properties (min 2 matches)
        are considered seeds. Returns their DB IDs so restore can skip them.
        """
        seedIds = {}
        # Properties to skip during fingerprint comparison:
        # - Tree infrastructure internals
        # - Per-boot random/volatile values
        # - Live object references (different memory address each boot)
        # - Timestamped metrics
        internalProps = {
            '_branch_path', 'manager', 'branch', 'inTree', 'complete',
            'objectTree', 'objectTables', 'objectTyping', 'objectTypingDict',
            'polServer', 'hostSys', 'subManagers', 'db',
            # §51 addendum 3: flush bookkeeping, never data
            'persistLock', 'deletedSinceSnapshot', 'persistGeneration',
            # §66 addendum 5: which classes the definition merge governs
            'mergeRestoredClasses',
            # §66 addendum 6: which classes this process has read back
            'restoredClassNames', 'restoreTrackingOn',
            # User: random per boot
            'sessionSecret', 'sessionCookie', 'sessionJWT',
            # isoSys: Docker container changes hostname each restart
            'networkName', 'IPaddress', 'domainName',
            # isoSys: timestamped memory metrics (contain datetime.now())
            'availableMainMemoryInBytes', 'percentMainMemoryUsed',
            'usedMainMemoryInBytes', 'freeMainMemoryInBytes',
            'swappedOutMemory', 'swappedInMemory',
            'freeSwapMemoryInBytes', 'usedSwapMemoryInBytes',
            'SwapMemoryConsumptionVectorInBytesPerVarMilliSeconds',
            # polariServer: random/volatile per boot
            'serverPasswordSaltDict', 'falconServer', 'lastCycleTime',
            'serverInstance', 'publicFrontendKey', 'privateFrontendKey'
        }

        # SNAPSHOT, not the live view (§66 addendum 5, 2026-09-19). Lazy boot
        # serves requests WHILE this runs, and a request that creates a row of
        # a class nobody had touched yet adds a KEY to objectTables mid-walk —
        # `RuntimeError: dictionary changed size during iteration`, which is
        # raised out of restoreTables() and fails the whole module admission
        # (`[LazyBoot] islemesh FAILED: dictionary changed size during
        # iteration`, live on polari-lean twice in a row, taking polariapps
        # and its dependents down with it). The same snapshot the merge in
        # polariServer._mergeRestoredRows already takes.
        # §66 addendum 5 (D2): the classes the definition MERGE governs are
        # EXEMPT from the fingerprint — see mergeGovernedClasses(). Their rows
        # restore by id and the merge folds the boot-time twin by name, so one
        # rule decides "already here" on both paths instead of two rules that
        # disagree. Everything else keeps the fingerprint unchanged.
        governed = self.mergeGovernedClasses()
        exempted = []
        for className, runtimeInstances in list(self.objectTables.items()):
            if not runtimeInstances:
                continue
            if className in governed:
                exempted.append(className)
                continue
            if className not in self.db.tables:
                continue
            if className not in self.objectTypingDict:
                continue

            polyTypedObj = self.objectTypingDict[className]

            try:
                columnNames, dataTuples = self.db.getAllInTable(className)
            except Exception:
                continue
            if not dataTuples:
                continue

            # Identifier columns (used for DB row ID extraction, excluded from comparison)
            idCols = set(polyTypedObj.identifiers)
            compareCols = [
                col for col in columnNames
                if col not in idCols and col not in internalProps
            ]
            if not compareCols:
                continue

            # Find the ID column index for extracting DB row IDs
            idColName = None
            idColIdx = None
            for idVar in polyTypedObj.identifiers:
                if idVar in columnNames:
                    idColName = idVar
                    idColIdx = columnNames.index(idVar)
                    break

            matchedDbIds = set()
            # Truthy/falsy string sets for boolean normalization
            _truthy = {'True', 'true', '1', '1.0'}
            _falsy = {'False', 'false', '0', '0.0', 'None', 'none', ''}

            for row in dataTuples:
                rowDict = dict(zip(columnNames, row))

                # Snapshot for the same reason as the outer loop: an
                # observer bumping a counter creates a SIBLING instance of
                # the class being fingerprinted while we walk it.
                for instId, instance in list(runtimeInstances.items()):
                    matchCount = 0
                    compareCount = 0

                    for col in compareCols:
                        if not hasattr(instance, col):
                            continue

                        dbVal = rowDict.get(col)
                        rtVal = getattr(instance, col)

                        # Skip if both are None/empty — not informative
                        if (dbVal is None or dbVal == '') and (rtVal is None or rtVal == '' or rtVal == []):
                            continue

                        compareCount += 1

                        # Try direct equality first
                        if dbVal == rtVal:
                            matchCount += 1
                            continue

                        # JSON-aware comparison: DB stores dicts/lists as JSON strings
                        # while runtime has Python objects (single vs double quotes)
                        if isinstance(dbVal, str) and (dbVal.startswith('{') or dbVal.startswith('[')):
                            try:
                                dbParsed = json.loads(dbVal)
                                if dbParsed == rtVal:
                                    matchCount += 1
                                    continue
                            except (json.JSONDecodeError, TypeError):
                                pass

                        # Normalize booleans: Python True/False vs SQLite 1/0
                        dbStr = str(dbVal)
                        rtStr = str(rtVal)
                        if rtStr == dbStr:
                            matchCount += 1
                        elif (rtStr in _truthy and dbStr in _truthy) or (rtStr in _falsy and dbStr in _falsy):
                            matchCount += 1

                    # Threshold: >=60% match rate. Min matches scales with column count:
                    # 1-3 comparable columns → require at least 1 match
                    # 4+ comparable columns → require at least 2 matches
                    # 0 comparable columns (all empty on both sides) → treat as match
                    minMatches = 1 if compareCount <= 3 else 2
                    isSeed = False
                    if compareCount == 0 and len(compareCols) > 0:
                        # All properties are empty/None on both sides — structurally identical
                        isSeed = True
                    elif compareCount > 0 and matchCount >= minMatches and (matchCount / compareCount) >= 0.6:
                        isSeed = True
                    if isSeed:
                        if idColIdx is not None and rowDict.get(idColName):
                            matchedDbIds.add(rowDict[idColName])
                        break  # Row matched a runtime instance, move to next row

            if matchedDbIds:
                seedIds[className] = matchedDbIds
                print(f'[DB] Found {len(matchedDbIds)} seed IDs for {className}', flush=True)

        if exempted:
            print(f'[DB] {len(exempted)} classes exempt from the seed '
                  f'fingerprint — the definition merge governs them and '
                  f'restores them by id (§66 addendum 5)', flush=True)
        return seedIds

    def __delete__(self, instance):
        #TODO Go through all polyTyping objects and delete them, close all file references.
        #WRITE CODE HERE
        super(self.__class__, self).delete()
        

    def __setattr__(self, name, value):
        if(type(value).__name__ == 'list'):
            #if name == "usersList" -> converting from list with value ", value, " to a polariList.
            #Instead of initializing a polariList, we try to just cast the list to be type polariList.
            value = polariList(value)
            value.jumpstart(treeObjInstance=self, varName=name)
        if(name == 'manager'):
            #TODO Write functionality to connect with a parent tree when/if manager is assigned.
            super(managerObject, self).__setattr__(name, value)
            return
        if(not hasattr(self,"complete") or (type(value).__name__ in dataTypesPython and type(value) != list and type(value).__name__ != "polariList")):
            super(managerObject, self).__setattr__(name, value)
            return
        if(not self.complete):
            super(managerObject, self).__setattr__(name, value)
            return
        polyObj = self.getObjectTyping(self.__class__)
        selfTuple = self.getInstanceTuple(instance=self)
        #In polyObj 'polyObj.className' potential references exist for this object.
        #Here, we get each variable that is a reference or a list of references to a
        #particular type of object.
        if type(value).__name__ != "list" and type(value).__name__ != "polariList":
            if(value == None or value == []):
                pass
            else:
                accountedObjectType = False
                accountedVariableType = False
                if(type(value).__class__.__name__ in polyObj.objectReferencesDict):
                    accountedObjectType = True
                    #print("Class type ", type(value).__class__.__name__, " accounted for in object typing for ", self.__class__.__name__)
                    if(polyObj.objectReferencesDict[type(value).__class__.__name__]):
                        accountedVariableType = True
                        #print("Accounted for class type ", value, " as sole value in variable ", name)
                newpolyObj = self.getObjectTyping(classObj=value.__class__)
                managerPolyTyping = self.getObjectTyping(self.__class__)
                if(not accountedVariableType):
                    managerPolyTyping.addToObjReferenceDict(referencedClassObj=value.__class__, referenceVarName=name)
                ids = self.getInstanceIdentifiers(value)
                valuePath = self.getTuplePathInObjTree(instanceTuple=tuple([newpolyObj.className, ids, value]))
                if(valuePath == [selfTuple]):
                    #print("found an instance already in the objectTree at the correct location:", value)
                    #Do nothing, because the branch is already accounted for.
                    pass
                elif(valuePath == None):
                    #add the new Branch
                    #print("Creating branch on manager for instance on variable ", name, " for instance: ", value)
                    newBranch = tuple([newpolyObj.className, ids, value])
                    self.addNewBranch(traversalList=[selfTuple], branchTuple=newBranch)
                    #Make sure the new branch has the current manager and the base as it's origin branch set on it.
                    if(self != value.branch):
                        value.branch = self
                    if(self != value.manager):
                        value.manager = self
                else:
                    #add as a duplicate branch
                    #print("Found an instance at a higher level which is now being moved to be a branch on the managed: ", value)
                    duplicateBranchTuple = tuple([newpolyObj.className, ids, tuple(valuePath)])
                    self.replaceOriginalTuple(self, originalPath=valuePath, newPath=[selfTuple,duplicateBranchTuple], newTuple=duplicateBranchTuple)
                    #Make sure the new branch has the current manager and the base as it's origin branch set on it.
                    if(value.branch != self):
                        value.branch = self
                    if(self != value.manager):
                        value.manager = self
        elif(type(value) == list or type(value).__name__ == "polariList"):
            #Adding a list of objects
            for inst in value:
                accountedObjectType = False
                accountedVariableType = False
                if(type(inst).__class__.__name__ in polyObj.objectReferencesDict):
                    accountedObjectType = True
                    #Class type, type(inst).__class__.__name__, accounted for in object typing for, self.__class__.__name__
                    if(polyObj.objectReferencesDict[type(inst).__class__.__name__]):
                        #Accounted for class type, inst, as sole value in variable, name
                        accountedVariableType = True
                newpolyObj = self.getObjectTyping(classObj=inst.__class__)
                managerPolyTyping = self.getObjectTyping(self.__class__)
                if(not accountedVariableType):
                    managerPolyTyping.addToObjReferenceDict(referencedClassObj=inst.__class__, referenceVarName=name)
                ids = self.getInstanceIdentifiers(inst)
                instPath = self.getTuplePathInObjTree(instanceTuple=tuple([newpolyObj.className, ids, inst]))
                if instPath == [selfTuple]:
                    #print("found an instance already in the objectTree at the correct location:", inst)
                    pass
                elif instPath == None:
                    #print("Creating branch on manager for instance in list on variable ", name, " for instance: ", inst)
                    newBranch = tuple([newpolyObj.className, ids, inst])
                    self.addNewBranch(traversalList=[selfTuple], branchTuple=newBranch)
                    #Make sure the new branch has the current manager and the base as it's origin branch set on it.
                    if(self != inst.branch):
                        inst.branch = self
                    if(self != inst.manager):
                        inst.manager = self
                else:
                    #print("Found an instance at a higher level which is now being moved to be a branch on the managed: ", inst)
                    duplicateBranchTuple = tuple([newpolyObj.className, ids, tuple(instPath)]) 
                    self.replaceOriginalTuple(self, originalPath = instPath, newPath=[selfTuple,duplicateBranchTuple], newTuple=duplicateBranchTuple)
                    #Make sure the new branch has the current manager and the base as it's origin branch set on it.
                    if(self != inst.branch):
                        inst.branch = self
                    if(self != inst.manager):
                        inst.manager = self
        #else:
            #print('Setting attribute to a value: ', value)
            #print('Found object: "', value ,'" being assigned to an undeclared reference variable: ', name, 'On object: ', self)
            #newpolyObj = self.getObjectTyping(classObj=value.__class__)
            #managerPolyTyping = self.getObjectTyping(self.__class__)
            #managerPolyTyping.addToObjReferenceDict(referencedClassObj=value.__class__, referenceVarName=name)
            #print('Setting attribute on manager using a new polyTyping: ', newpolyObj.className, '; and set manager\'s new reference dict: ', managerPolyTyping.objectReferencesDict)
            #print(newpolyObj.className, 'object placed on manager ', self,' it\'s referenceDict after allocation is: ', newpolyObj.objectReferencesDict)
            #if(self.identifiersComplete(value)):
            #ids = self.getInstanceIdentifiers(value)
            #valuePath = self.getTuplePathInObjTree(instanceTuple=tuple([newpolyObj.className, ids, value]))
            #if(valuePath == [selfTuple]):
                #print("found an instance already in the objectTree at the correct location:", value)
                #Do nothing, because the branch is already accounted for.
            #    pass
            #elif(valuePath == None):
                #add the new Branch
                #print("Creating branch on manager for variable ", name," for instance: ", value)
            #    newBranch = tuple([newpolyObj.className, ids, value])
            #    self.addNewBranch(traversalList=[selfTuple], branchTuple=newBranch)
                #Make sure the new branch has the current manager and the base as it's origin branch set on it.
            #    if(self != value.branch):
            #        value.branch = self
            #    if(self != value.manager):
            #        value.manager = self
            #else:
                #add as a duplicate branch
                #print("Found an instance at a higher level which is now being moved to be a branch on the managed: ", value)
            #    duplicateBranchTuple = tuple([newpolyObj.className, ids, tuple(valuePath)])
            #    self.replaceOriginalTuple(self, originalPath=valuePath, newPath=[selfTuple,duplicateBranchTuple], newTuple=duplicateBranchTuple)
                #Make sure the new branch has the current manager and the base as it's origin branch set on it.
            #    if(self != value.branch):
            #        value.branch = self
            #    if(self != value.manager):
            #        value.manager = self
        #print("Finished setting value of ", name, " to be ", value)
        super(managerObject, self).__setattr__(name, value)

    def getChildInstancesReferencingParent(self, parentClassName, parentId):
        """Find all child instances across all multi-inheritance child classes that
        reference a given parent instance.

        Args:
            parentClassName: The class name of the parent being referenced.
            parentId: The polari ID of the parent instance.

        Returns:
            Dict of {childClassName: [childInstance, ...]} for children that
            reference this parent. Empty dict if no references found.
        """
        results = {}
        parentTyping = self.objectTypingDict.get(parentClassName)
        if parentTyping is None:
            return results
        for childClassName in parentTyping.inheritedByClasses:
            childTyping = self.objectTypingDict.get(childClassName)
            if childTyping is None:
                continue
            # Find which variable on the child holds the parent reference
            parentVarNames = [
                varName for varName, parentCls in childTyping.inheritsFrom.items()
                if parentCls == parentClassName
            ]
            childInstances = self.objectTables.get(childClassName, {})
            for childId, childInst in childInstances.items():
                for varName in parentVarNames:
                    parentRef = getattr(childInst, varName, None)
                    if parentRef is not None and getattr(parentRef, 'id', None) == parentId:
                        if childClassName not in results:
                            results[childClassName] = []
                        results[childClassName].append(childInst)
                        break  # Don't double-count same child
        return results

    #Deletes a tree node, deletes all dependent tree nodes with no existing duplicates
    def deleteTreeNode(self, className, nodePolariId, baseDeleteData=None, deleteData=None, instancesDeleted=[], migratedInstances=[], startDelete=True):
        if(startDelete == True):
            instToDelete = self.objectTables[className][nodePolariId]
            instancesDeleted.append(nodePolariId)
            tupToDelete = self.getInstanceTuple(instToDelete)
            deletePath = self.getTuplePathInObjTree(tupToDelete)

            # §51 addendum 3 — TOMBSTONE. A flush already in flight
            # snapshotted objectTables before this delete and would
            # write the row back; the tombstone is what tells the write
            # phase to drop it. Recorded for BOTH branches below, and
            # before either of them, so an exception on the way out
            # still leaves the intent recorded.
            self.noteTreeDeletion(className, nodePolariId)

            # Handle instances that are in objectTables but not in objectTree
            # This occurs when instances are created without a branch parameter
            if(deletePath == None):
                # Simply remove from objectTables
                del self.objectTables[className][nodePolariId]
                self._traceDeleteCascade(className, nodePolariId, instancesDeleted, migratedInstances)
                return (instancesDeleted, migratedInstances)

            deleteData = (instToDelete, tupToDelete, deletePath)
            (baseInstToDelete, baseTupToDelete, baseDeletePath) = deleteData
            baseDeleteData = deleteData
        else:
            (baseInstToDelete, baseTupToDelete, baseDeletePath) = baseDeleteData
            (instToDelete, tupToDelete, deletePath) = deleteData
        #Get all duplicates and main nodes branching from current main node.
        pathsList = self.getAllPathsForTupleInObjTree(tupToDelete)
        #remove current main branch node from the list so we don't immediately delete it.
        removeIndex = None
        curIndex = 0
        for somePath in pathsList:
            if(somePath[len(baseDeletePath)-1] == tupToDelete):
                removeIndex = curIndex
                break
            else:
                curIndex += 1
        if(removeIndex != None):
            pathsList.remove(removeIndex)
        else:
            raise ValueError("Something has gone very wrong... trying to delete node but main node cannot be located, it may have been deleted already?")
        #Go through all duplicates and delete them
        for nodePath in pathsList:
            tempPath = nodePath
            tempPath.pop()
            treeBranch = self.getBranchNode(tempPath)
            #Remove the duplicateNode from the treeBranch
            treeBranch.remove(nodePath[len(nodePath)-1])
        #Access the main node
        treeBranch = self.getBranchNode(baseDeletePath)
        #
        duplicates = []
        mainNodes = []
        for subBranchTuple in treeBranch.keys():
            valueType = subBranchTuple[2].__class__.__name__
            if(valueType == "tuple" or valueType=="NoneType"):
                duplicates.append(subBranchTuple)
            else:
                mainNodes.append(subBranchTuple)
        #Go through all duplicate nodes and delete them since we know they
        #should not be migrated.
        for duplicateKey in duplicates:
            treeBranch.remove(duplicateKey)
        #
        baseDeletePathLength = len(baseDeletePath)
        #Go through main nodes and see whether they can be migrated outside of
        #the current sub-tree being deleted.
        #If they can, migrate them.  If not, delete them and their sub-tree.
        for mainKey in mainNodes:
            #Get all paths
            pathsList = self.getAllPathsForTupleInObjTree(mainKey)
            #Compare to see if any paths exist outside of baseDeletePath
            insidePaths = []
            outsidePaths = []
            for somePath in pathsList:
                isOutside = False
                somePathLength = len(somePath)
                if(baseDeletePathLength <= somePathLength):
                    iter = range(0,baseDeletePathLength - 1)
                    for i in iter:
                        if(not somePath[i] == baseDeletePath[i]):
                            isOutside = True
                            break
                    if(isOutside):
                        outsidePaths.append(somePath)
                    else:
                        insidePaths.append(somePath)
                else:
                    #Since it is lower level than delete path, cannot possibly
                    #be under the deleted sub-tree, so we migrate the sub-tree.
                    #Note: Under normal conditions this should never happen because
                    #main nodes should always exist at lowest path length...
                    #will put it here just in case though.
                    outsidePaths.append(somePath)
            #Delete all duplicates on inside paths
            for inPath in insidePaths:
                tempPath = inPath
                tempPath.pop()
                inBranch = self.getBranchNode(tempPath)
                #Remove the duplicateNode from the treeBranch
                inBranch.remove(inPath[len(inPath)-1])
            shortestPath = None
            #If no outside paths exist, the main node and it's sub-tree must be deleted.
            if(len(outsidePaths) == 0):
                newTupToDelete = mainKey
                newInstToDelete = mainKey[2]
                instancesDeleted.append(newInstToDelete)
                newDeletePath = self.getTuplePathInObjTree(newTupToDelete)
                newDeleteData = (newInstToDelete, newTupToDelete, newDeletePath)
                (instancesDeleted, migratedInstances) = self.deleteTreeNode(className=className, nodePolariId=nodePolariId, baseDeleteData=baseDeleteData, deleteData=newDeleteData, instancesDeleted=instancesDeleted, migratedInstances=migratedInstances, startDelete=False)
            #If an outside path exists, find the path with shortest length, and migrate to it.
            else:
                shortestPath = outsidePaths[0]
                shortestPathLength = len(shortestPath)
                for outPath in outsidePaths:
                    if(len(shortestPath) < shortestPathLength):
                        shortestPath = outPath
                        shortestPathLength = len(outPath)
                migratedInstances = self.migrateTreeNode(originalPath=mainKey,newPath=shortestPath,migratedInstances=migratedInstances)
        if(startDelete == True):
            # ct-1: the cascade this delete caused, journaled under the same cause (design §3).
            self._traceDeleteCascade(className, nodePolariId, instancesDeleted, migratedInstances)
        return (instancesDeleted, migratedInstances)

    #Migration of a tree node should only occur as a part of the deletion process,
    #since the process of deletion can create an irregulariy if not handled.
    #Under normal circumstances all migrations would be simple migrations since
    #they happen when a new node is created at a lower path length than it's
    #current existing main node.
    def migrateTreeNode(self, originalPath, newPath, migratedInstances, removeOriginal=True):
        #Get the branch we want to load the new branch onto
        targetPath = newPath
        targetPath.pop()
        originalParentPath = originalPath
        originalParentPath.pop()
        originalParentInstance = originalParentPath[len(originalParentPath)-1][2]
        originalInstance = originalPath[len(originalPath)-1][2]
        targetBranch = self.getBranchNode(targetPath)
        #Remove the duplicate being replaced
        targetBranch.remove(newPath[len(newPath)-1])
        #Get the original branch that needs to be migrated.
        originalTuple = originalPath[len(originalPath)-1]
        originalBranch = self.getBranchNode(originalPath)
        originalParentBranch = self.getBranchNode(originalParentPath)
        #Check if the branch being migrated to is at an equal or lower depth than
        #the current location, if it is we can directly skip the need for a
        #complex migration process and just move the branch at once.
        if(len(newPath) <= len(originalPath)):
            #Directly move the branch over to the new location.
            targetBranch[originalTuple] = originalBranch
            #Then remove the node from the previous location on original parent branch.
            originalParentBranch.remove(originalTuple)
            if(not removeOriginal):
                #TODO Instead, ensure it is replaced with a duplicate.
                self.getDuplicateInstanceTuple(originalTuple[2])
            else:
                classType = originalTuple[2].__class__.__name__
                self.removeInstanceReferences(instanceWithReferences=originalParentInstance, instanceReferenced=originalInstance)
                #TODO All references to this instance should be removed from the instance
                #that the parent branch references.
            #...
            #Now that it has been successfully migrated and removed from it's
            #original location, we add it to migrated objects and return it.
            migratedInstances.append(originalTuple[2])
        #Now it gets complicated.. first, record what the path shift is.  We will
        #need that to determine what main nodes, if any, will need to move.
        else:
            newPathLength = len(newPath)
            pathShift = len(originalPath) - newPathLength
            mainNodes = []
            for subBranchTuple in originalBranch.keys():
                valueType = subBranchTuple[2].__class__.__name__
                #Ignore duplicates and add all main nodes to a list.
                if(valueType != "tuple" and valueType!="NoneType"):
                    mainNodes.append(subBranchTuple)
            #Go through each main node and compare all of their paths to see if any
            #would be a shorter path than a what simple migration would result in.
            for someNode in mainNodes:
                #Get all paths
                pathsList = self.getAllPathsForTupleInObjTree(someNode)
                #Check to see if any path shorter than the converted path will exist.
                shortestPathLength = newPathLength
                shortestPath = None
                foundShorterPath = False
                for somePath in pathsList:
                    if(len(somePath) < shortestPathLength):
                        shortestPathLength = len(somePath)
                        shortestPath = somePath
                        foundShorterPath = True
                if(foundShorterPath):
                    #TODO migrate to the shorter path and replace with duplicate while leaving references.
                    pass
                else:
                    migratedInstances.append(someNode[2])
                
    #Removes all references to a given instance from a given instance's variables.
    def removeInstanceReferences(self, instanceWithReferences, instanceReferenced):
        #Get polyTyping for instances
        instanceVars = instanceWithReferences.__dict__
        instanceReferencedType = instanceReferenced.__class__.__name__
        instanceReferencedTyping = self.objectTypingDict(instanceReferencedType)
        variablesWithReferences = instanceReferencedTyping.objectReferencesDict[instanceWithReferences.__class__.__name__]
        for someVar in variablesWithReferences:
            if(someVar in instanceVars.keys()):
                varVal = getattr(instanceWithReferences, someVar)
                varType = varVal.__class__.__name__
                if(varType == instanceReferencedType):
                    if(instanceReferenced == varVal):
                        setattr(instanceWithReferences,someVar,None)
                elif(varType == "list" or varType == "polariList"):
                    indexDict = {}
                    index = 0
                    indexCount = 0
                    for elem in varVal:
                        elemType = elem.__class__.__name__
                        if(elemType == instanceReferencedType):
                            if(instanceReferenced == elem):
                                indexDict[indexCount] = index
                    for i in range(0, indexCount):
                        removeIndex = indexDict[i] - i
                        varVal.pop(removeIndex)
                    #After removing all instance matches from the list, we set it.
                    setattr(instanceWithReferences,someVar,varVal)

    def _removeClassFromTree(self, branch, className):
        """Recursively remove all tuple keys where key[0] == className from the objectTree."""
        if not isinstance(branch, dict):
            return 0
        removed = 0
        keysToRemove = [k for k in branch if isinstance(k, tuple) and len(k) > 0 and k[0] == className]
        for k in keysToRemove:
            del branch[k]
            removed += 1
        for k in list(branch.keys()):
            if isinstance(branch[k], dict):
                removed += self._removeClassFromTree(branch[k], className)
        return removed

    def purgeObjectType(self, className):
        """Cleanly remove all traces of a class: instances, DB table, typing, CRUDE, and tree entries."""
        summary = {
            'instancesPurged': 0,
            'dbTableDropped': False,
            'typingRemoved': False,
            'crudeDeactivated': False,
            'treeEntriesRemoved': 0
        }

        # 1. Purge instances from objectTables
        if className in self.objectTables:
            summary['instancesPurged'] = len(self.objectTables[className])
            # §51 addendum 3 — a purge is a delete of every row of the
            # class; tombstone each so a flush in flight cannot write
            # the class back out of its own snapshot.
            for purgedId in list(self.objectTables[className].keys()):
                self.noteTreeDeletion(className, purgedId)
            del self.objectTables[className]

        # 2. Purge DB table
        if self.db is not None and className in self.db.tables:
            self.db.deleteAllFromTable(className)
            self.db.dropTable(className)
            summary['dbTableDropped'] = True

        # 3. Remove typing
        if className in self.objectTypingDict:
            typingObj = self.objectTypingDict[className]
            del self.objectTypingDict[className]
            if typingObj in self.objectTyping:
                self.objectTyping.remove(typingObj)
            summary['typingRemoved'] = True

        # 4. Remove CRUDE endpoint
        if hasattr(self, 'polServer') and self.polServer is not None:
            crudeToRemove = None
            for crude in self.polServer.crudeObjectsList:
                if crude.apiObject == className:
                    crudeToRemove = crude
                    break
            if crudeToRemove is not None:
                self.polServer.crudeObjectsList.remove(crudeToRemove)
                if crudeToRemove.apiName in self.polServer.uriList:
                    self.polServer.uriList.remove(crudeToRemove.apiName)
                summary['crudeDeactivated'] = True

        # 5. Remove from objectTree
        if self.objectTree is not None:
            summary['treeEntriesRemoved'] = self._removeClassFromTree(self.objectTree, className)

        print(f'[purgeObjectType] Purged {className}: {summary}', flush=True)
        return summary

    #Takes in all information needed to access a class and returns a formatted json string
    def getJSONforClass(self, absDirPath = os.path.dirname(os.path.realpath(__file__)), definingFile = isoSys.bootupPathStem(os.path.realpath(__file__)), className = 'testClass', passedInstances = None):
        classVarDict = self.getJSONdictForClass(absDirPath=absDirPath,definingFile=definingFile,className=className, passedInstances=passedInstances)
        JSONstring = json.dumps(classVarDict)
        return JSONstring

    def getObjectSourceDetailsANDvalidateInstances(self, passedInstances):
        # Avoid printing instance repr which can be expensive or fail
        returnDict = {'passedInstances':passedInstances, 'className':None, 'absDirPath':None, 'definingFile':None}
        #print("Initialized returnDict.")
        className = None
        classNames = []
        for someInst in passedInstances:
            if(not someInst.__class__.__name__ in classNames):
                classNames.append(someInst.__class__.__name__)
        #print("Reached end of first loop.")
        if(len(classNames)>=1):
            className = classNames[0]
            returnDict['className'] = className
        elif(len(classNames) == 0):
            return {}
        else:
            errMsg = "In \'getJSONdictForClass\' the parameter passedInstances should contain one or more values and all be of one type, instead had list: " + str(classNames)
            raise ValueError(errMsg)
        #print("Got past valueError, confirming only one class type in list")
        #Go through and find correct polyTyping.
        correctObjectTyping = None
        for somePolyTyping in self.objectTyping:
            if(somePolyTyping.className == className):
                correctObjectTyping = somePolyTyping
                break
        if(correctObjectTyping == None):
            errMsg = "PolyTyping for type " + className + " could not be found!"
            raise ValueError(errMsg)
        # print("PolyTyping for object type ", className, " is found on PolyTyping instance ", correctObjectTyping)  # Verbose
        # print("The object Typing\'s polariSourceFile is ", correctObjectTyping.polariSourceFile)  # Verbose
        # Handle dynamic classes that don't have source files
        if correctObjectTyping.polariSourceFile is None:
            # print("Dynamic class detected - no source file")  # Verbose
            returnDict['absDirPath'] = None
            returnDict['definingFile'] = None
            returnDict['isDynamic'] = True
            return returnDict
        # print("The executable object\'s file name is ", correctObjectTyping.polariSourceFile.name)  # Verbose
        # print("The executable object\'s path is ", correctObjectTyping.polariSourceFile.Path)  # Verbose
        returnDict['absDirPath'] = correctObjectTyping.polariSourceFile.Path
        returnDict['definingFile'] = correctObjectTyping.polariSourceFile.name
        if(returnDict['absDirPath'] == None):
            raise ValueError("No value found for Path on source file for class "+className)
        elif(returnDict['absDirPath'] == None):
            raise ValueError("No value found for file name on source file for class "+className)
        # print("Passing back returnDict.")  # Verbose
        return returnDict


    #Gets all data for a class and returns a Dictionary which is convertable to a json object.
    def getJSONdictForClass(self, passedInstances, varsLimited=[]):
        # print("[getJSONdictForClass] START - passedInstances:", passedInstances, " varsLimited: ", varsLimited)  # Verbose
        # Automatically exclude internal treeObject variables from API responses.
        # These are framework infrastructure variables, not user-defined data.
        # Merge any explicitly limited vars with the internal vars set.
        varsLimited = set(varsLimited) | TREE_OBJECT_INTERNAL_VARS
        try:
            if(type(passedInstances).__name__ == "dict"):
                passedInstances = list(passedInstances.values())
            # print("[getJSONdictForClass] After dict conversion, passedInstances length:", len(passedInstances))  # Verbose
            if(len(passedInstances) > 0):
                objSourceDetailsDict = self.getObjectSourceDetailsANDvalidateInstances(passedInstances=passedInstances)
                # print("[getJSONdictForClass] objSourceDetailsDict:", objSourceDetailsDict)  # Verbose
                #Path to the Directory the file is in.
                absDirPath = objSourceDetailsDict.get('absDirPath')
                #The name of the file which contains the given class.
                definingFile = objSourceDetailsDict.get('definingFile')
                #The name of the class being retrieved.
                className = objSourceDetailsDict.get('className')
            else:
                objSourceDetailsDict = {}
            #
            # varsLimited is already set above with internal vars merged
            # print("[getJSONdictForClass] Successfully extracted details.")  # Commented out - too verbose
        except Exception as e:
            print("[getJSONdictForClass] ERROR in initial processing:", str(e))
            import traceback
            traceback.print_exc()
            raise
        #If an instance or list of instances of the same type are passed, grabs the class name.
        if(passedInstances!=None):
            if(isinstance(passedInstances, list)):
                if(passedInstances != []):
                    className = passedInstances[0].__class__.__name__
                else:
                    className = passedInstances.__class__.__name__
            else:
                className = passedInstances.__class__.__name__
        #Gives access to the class by importing it and simultaneously passes in the method for instantiating it.
        #returnedClassInstantiationMethod = getAccessToClass(absDirPath, definingFile, className, True)
        classVarDict = [
            {
                "class":className,
                #A list of variables which will be excluded from data transmitted for each instance.
                # Convert set to list for JSON serialization
                "varsLimited":list(varsLimited),
                "data":[
                    #Left empty so that instance data can be entered
                ]
            }
        ]
        #dataEntriesList = classVarDict[0]["data"]
        #Accounts for the case where a list of instances of the same class are passed into the function
        if(isinstance(passedInstances, list)):
            for someInstance in passedInstances:
                classInstanceDict = {}
                classInfoDict = someInstance.__dict__
                #print('Printing Class Info: ' + str(classInfoDict))
                for classElement in classInfoDict:
                    if(not callable(getattr(someInstance, classElement)) and not classElement in varsLimited):
                        classInstanceDict[classElement] = None
                classVarDict[0]["data"].append( self.getJSONclassInstance(someInstance, classInstanceDict) )
        elif(passedInstances == None):
            pass
            #if(passedInstances == None):
                #classInstance = returnedClassInstantiationMethod()
                #classInfoDict = classInstance.__dict__
        else: #Accounts for the case where only a single instance of the class is passed into the function
            classInstanceDict = {}
            classInfoDict = passedInstances.__dict__
            for classElement in classInfoDict:
                #print('got attribute: ' + classElement)
                if(not callable(getattr(passedInstances, classElement)) and not classElement in varsLimited):
                    classInstanceDict[classElement] = None
                    #print('not callable attribute: ' + classElement)
            classVarDict[0]["data"].append( self.getJSONclassInstance(passedInstances, classInstanceDict) )
        #print('Class Variable Dictionary: ', classVarDict)
        return classVarDict

    #If the Object's PolyTypedObject exists on the given manager object
    def getObjectTyping(self, classObj=None, className=None, classInstance=None ):
        if className != None:
            for objType in self.objectTyping:
                if(objType.className == className):
                    return objType
        elif classInstance != None:
            for objType in self.objectTyping:
                if(objType.className == classInstance.__class__.__name__):
                    return objType
        elif classObj != None:
            for objType in self.objectTyping:
                if(objType.className == classObj.__name__):
                    return objType
        else:
            print("You called the \'getObjectTyping\' function without passing any parameters!  Must pass one of the three parameter options, the string name of the class, an instance of the class, or the class defining object itself \'__class__\'.")
        obj = None
        if className != None:
            print("Attempted to retrieve a polyTypedObject that does not exist \"", className, "\" using it\'s name as a string.  Cannot generate a default polyTypedObject using a passed string, pass either an object instance or the class object \'__class__\' to generate a default polyTypedObject.")
        elif classInstance != None:
            if(classInstance.__class__.__name__ == 'polyTypedObject' or classInstance.__class__.__name__ == 'polyTypedVariable'):
                print('Trying to create typing for polyTyping when it should already exist.')
            else:
                obj = self.makeDefaultObjectTyping(classInstance=classInstance)
        elif classObj != None:
            if(classObj.__name__ == 'polyTypedObject' or classObj.__name__ == 'polyTypedVariable'):
                print('Trying to create typing for polyTyping when it should already exist.')
            else:
                obj = self.makeDefaultObjectTyping(classObj=classObj)
        return obj

    def getJSONclassInstance(self, passedInstance, classInstanceDict):
        dataTypesPython = ['str','int','float','complex','list','tuple','range','dict','set','frozenset','bool','bytes','bytearray','memoryview', 'NoneType']
        #print("entered getJSONclassInstance()")
        for someVariableKey in classInstanceDict.keys():
            curAttr = getattr(passedInstance, someVariableKey)
            curAttrType = type(curAttr).__name__
            #print("adding elem of type ", curAttrType ," with value: ", curAttr)
            #Handles Cases where particular classes must be converted into a string format.
            if(curAttrType == 'dateTime'):
                classInstanceDict[someVariableKey] = curAttr.strftime()
            elif(curAttrType == 'struct_time'):
                classInstanceDict[someVariableKey] = time.strftime('%Y-%m-%dT%H:%M:%SZ',curAttr)
            elif(curAttrType == 'TextIOWrapper'):
                classInstanceDict[someVariableKey] = curAttr.name
            elif(curAttrType == 'type'):
                classInstanceDict[someVariableKey] = str(curAttr)
            elif(curAttrType == 'bytes' or curAttrType == 'bytearray'):
                #print('found byte var ', someVariableKey, ': ', classInstanceDict[someVariableKey])
                classInstanceDict[someVariableKey] = curAttr.decode()
            elif(curAttrType == 'dict'):
                classInstanceDict[someVariableKey] = self.convertSetTypeIntoJSONdict(curAttr)
            elif(curAttrType == 'tuple' or curAttrType == 'list' or curAttrType == 'polariList'):
                #print('found byte var ', someVariableKey, ': ', classInstanceDict[someVariableKey])
                classInstanceDict[someVariableKey] = self.convertSetTypeIntoJSONdict(curAttr)
            elif(inspect.ismethod(curAttr)):
                #print('found bound method (not adding this) ', someVariableKey, ': ', getattr(passedInstance, someVariableKey))
                errMsg = "Found a class method - " + curAttr + " being set as a key"
                raise ValueError(errMsg)
                classInstanceDict[someVariableKey] = "Method-" + curAttr.__name__
            elif(type(curAttr).__name__ == "App"):
                classInstanceDict[someVariableKey] = "FALCON-API-APP-REFERENCE"
            elif(inspect.isclass(type(curAttr)) and not curAttrType in dataTypesPython):
                #For now just set the value to be the name of the class, will build functionality to put in list of identifiers as a string. Ex: 'ClassName(id0:val0, id1:val1)'
                #print('found custom class or type ', someVariableKey, ': ', getattr(passedInstance, someVariableKey))
                if(not type(curAttr).__name__ in self.objectTypingDict.keys()):
                    raise Exception("invalid type detected : " + type(curAttr).__name__)
                instIds = ["CLASS-" + curAttrType + "-REFERENCE", self.convertSetTypeIntoJSONdict(passedSet=self.getInstanceIdentifiers(curAttr))]
                classInstanceDict[someVariableKey] = instIds
            #Other cases are cleared, so it is either good or it is unaccounted for so we should let it throw an error.
            else:
                #print('Standard type: ', type(getattr(passedInstance, someVariableKey)), getattr(passedInstance, someVariableKey))
                classInstanceDict[someVariableKey] = getattr(passedInstance, someVariableKey)
        return classInstanceDict

    def resolveConfiguredFields(self, instance, profileConfig):
        """Resolve fields from referenced objects based on a field profile config.

        Args:
            instance: The object instance whose references to resolve.
            profileConfig: A dict keyed by variable name, each value having
                'targetClass', 'fields', 'excludeFields' keys.

        Returns:
            dict: { varName: { fieldName: value, ... }, ... } for all resolved refs.
        """
        result = {}
        jsonPrimitiveTypes = (str, int, float, bool, type(None))

        for varName, config in profileConfig.items():
            targetClass = config.get('targetClass', '')
            fields = config.get('fields', '*')
            excludeFields = set(config.get('excludeFields', []))

            refInst = getattr(instance, varName, None)
            if refInst is None:
                continue

            # Handle string IDs (post-DB reload) by looking up in objectTables
            if isinstance(refInst, str):
                parentTables = self.objectTables.get(targetClass, {})
                refInst = parentTables.get(refInst)
                if refInst is None:
                    continue

            # Determine field list
            if fields == '*':
                targetTyping = self.objectTypingDict.get(targetClass)
                if targetTyping and hasattr(targetTyping, 'polyTypedVars'):
                    fieldList = [v.name for v in targetTyping.polyTypedVars]
                else:
                    fieldList = [k for k in refInst.__dict__.keys()
                                 if not k.startswith('_')]
                fieldList = [f for f in fieldList
                             if f not in excludeFields and f not in TREE_OBJECT_INTERNAL_VARS]
            else:
                fieldList = [f for f in fields if f not in excludeFields]

            # Serialize each field — only include JSON-primitive types
            resolvedData = {}
            for fieldName in fieldList:
                val = getattr(refInst, fieldName, None)
                if isinstance(val, jsonPrimitiveTypes):
                    resolvedData[fieldName] = val
                elif isinstance(val, (list, tuple)):
                    # Include lists only if all elements are primitives
                    if all(isinstance(item, jsonPrimitiveTypes) for item in val):
                        resolvedData[fieldName] = list(val)
                elif isinstance(val, dict):
                    # Include dicts only if all values are primitives
                    if all(isinstance(v, jsonPrimitiveTypes) for v in val.values()):
                        resolvedData[fieldName] = dict(val)
                # Skip nested object references to avoid circular issues

            if resolvedData:
                result[varName] = resolvedData

        return result

    #Converts a passed in list, tuple, or python dictionary into a jsonifiable dictionary where the keys are the datatypes in python
    def convertSetTypeIntoJSONdict(self, passedSet):
        #print("Entered \'convertSetTypeIntoJSONdict\' for value: ", passedSet)
        returnVal = None
        if(type(passedSet).__name__ == 'tuple' or type(passedSet).__name__ == 'list' or type(passedSet).__name__ == 'polariList'):
            returnVal = []
            for elem in passedSet:
                elemType = type(elem).__name__
                #Handles Cases where particular classes must be converted into a string format.
                if(elemType == 'dateTime'):
                    returnVal.append(elem.strftime())
                elif(elemType == 'struct_time'):
                    returnVal.append(time.strftime('%Y-%m-%dT%H:%M:%SZ',elem))
                elif(elemType == 'TextIOWrapper'):
                    returnVal.append(elem.name)
                elif(elemType == 'type'):
                    returnVal.append(str(elem))
                elif(elemType == 'bytes' or elemType == 'bytearray'):
                    #print('found byte var ', someVariableKey, ': ', classInstanceDict[someVariableKey])
                    returnVal.append(elem.decode())
                elif(elemType == 'tuple' or elemType == 'list' or elemType == 'polariList'):
                    returnVal.append(self.convertSetTypeIntoJSONdict(passedSet=elem))
                elif(elemType == 'dict'):
                    returnVal.append(self.convertSetTypeIntoJSONdict(passedSet=elem))
                elif(elemType == "App"):
                    returnVal.append("FALCON-API-APP-REFERENCE")
                elif(inspect.ismethod(elem)):
                    #print('found bound method (not adding this) ', someVariableKey, ': ', getattr(passedInstance, someVariableKey))
                    returnVal.append({"__method__":{"name":elem.__name__,"parameterSignature":inspect.signature(elem),"parameterQuery":[],"execute":False}})
                elif(inspect.isclass(type(elem)) and not elemType in dataTypesPython):
                    #For now just set the value to be the name of the class, will build functionality to put in list of identifiers as a string. Ex: 'ClassName(id0:val0, id1:val1)'
                    #print('found custom class or type ', elemType, ' with value ', elem, 'in passed set ', passedSet)
                    if(not type(elem).__name__ in self.objectTypingDict.keys()):
                        raise Exception("invalid type detected : " + type(elem).__name__)
                    instIds = ["CLASS-" + elemType + "-REFERENCE", self.convertSetTypeIntoJSONdict(passedSet=self.getInstanceIdentifiers(elem))]
                    returnVal.append(instIds)
                #Other cases are cleared, so it is either good or it is unaccounted for so we should let it throw an error.
                else:
                    #print('Standard type: ', type(getattr(passedInstance, someVariableKey)))
                    returnVal.append(elem)
        elif(type(passedSet).__name__ == 'dict'):
            #print("Entered Dict section of parsing...")
            returnVal = {}
            convertedKeyMap = {}
            tupleKeysNumbering = 0
            classKeyNumbering = 0
            #Creates a map of old key values - to - valid key values for json.
            for keyVal in passedSet.keys():
                elemType = type(keyVal).__name__
                #Handles Cases where particular classes must be converted into a string format.
                if(type(keyVal).__name__ == 'dateTime'):
                    convertedKeyMap[keyVal] = keyVal.strftime()
                elif(type(keyVal).__name__ == 'TextIOWrapper'):
                    convertedKeyMap[keyVal] = keyVal.name
                elif(type(keyVal).__name__ == 'TextIOWrapper'):
                    convertedKeyMap[keyVal] = str(keyVal)
                elif(type(keyVal).__name__ == 'bytes' or type(keyVal).__name__ == 'bytearray'):
                    #print('found byte var ', someVariableKey, ': ', classInstanceDict[someVariableKey])
                    convertedKeyMap[keyVal] = keyVal.decode()
                elif(type(keyVal).__name__ == 'tuple'):
                    convertedKeyMap[keyVal] = "TUPLE-KEY-" + str(tupleKeysNumbering)
                    tupleKeysNumbering += 1
                elif(inspect.isclass(type(keyVal)) and not type(keyVal).__name__ in dataTypesPython):
                    #For now just set the value to be the name of the class, will build functionality to put in list of identifiers as a string. Ex: 'ClassName(id0:val0, id1:val1)'
                    #print('found custom class or type ', someVariableKey, ': ', getattr(passedInstance, someVariableKey))
                    convertedKeyMap[keyVal] = "CLASS-KEY-" + type(keyVal).__name__ + "-" + str(classKeyNumbering)
                    classKeyNumbering += 1
                #Other cases are cleared, so it is either good or it is unaccounted for so we should let it throw an error.
                else:
                    #print('Standard type: ', type(getattr(passedInstance, someVariableKey)))
                    convertedKeyMap[keyVal] = keyVal
            for keyVal in passedSet.keys():
                correctedKey = convertedKeyMap[keyVal]
                if("TUPLE-KEY" in convertedKeyMap[keyVal]):
                    returnVal[convertedKeyMap[keyVal]] = self.convertSetTypeIntoJSONdict(passedSet=keyVal)
                    correctedKey = correctedKey + "-VALUE"
                #Handles Cases where particular classes must be converted into a string format.
                if(type(passedSet[keyVal]).__name__ == 'dateTime'):
                    returnVal[correctedKey] = passedSet[keyVal].strftime()
                elif(type(passedSet[keyVal]).__name__ == 'TextIOWrapper'):
                    returnVal[correctedKey] = passedSet[keyVal].name
                elif(type(passedSet[keyVal]).__name__ == 'type'):
                    returnVal[correctedKey] = str(passedSet[keyVal])
                elif(type(passedSet[keyVal]).__name__ == 'bytes' or type(passedSet[keyVal]).__name__ == 'bytearray'):
                    #print('found byte var ', someVariableKey, ': ', classInstanceDict[someVariableKey])
                    returnVal[correctedKey] = passedSet[keyVal].decode()
                elif(type(passedSet[keyVal]).__name__ == 'tuple' or type(passedSet[keyVal]).__name__ == 'list' or type(passedSet[keyVal]).__name__ == 'dict' or type(passedSet[keyVal]).__name__ == 'polariList'):
                    returnVal[correctedKey] = self.convertSetTypeIntoJSONdict(passedSet=keyVal)
                elif(inspect.isclass(type(passedSet[keyVal])) and not type(passedSet[keyVal]).__name__ in dataTypesPython):
                    #For now just set the value to be the name of the class, will build functionality to put in list of identifiers as a string. Ex: 'ClassName(id0:val0, id1:val1)'
                    #print('found custom class or type ', someVariableKey, ': ', getattr(passedInstance, someVariableKey))
                    returnVal[correctedKey] = type(passedSet[keyVal]).__name__
                #Other cases are cleared, so it is either good or it is unaccounted for so we should let it throw an error.
                else:
                    #print('Standard type: ', type(getattr(passedInstance, someVariableKey)))
                    returnVal[keyVal] = keyVal
        else:
            ValueError("Passed invalid value into ")
        returnJSON = [{type(passedSet).__name__:returnVal}]
        return returnJSON

    #
    def getListOfInstancesAtDepth(self, target_depth, depth=0, traversalList=[], source=None):
        #print("In \'getListOfClassInstances\' branch with traveral list : ", traversalList)
        if(source==None):
            source = self
        ids = self.getInstanceIdentifiers(source)
        sourceTuple = tuple([source.__class__.__name__, ids, source])
        instanceList = []
        tempList = []
        if(traversalList != None):
            branch = self.getBranchNode(traversalList = traversalList)
            #Handles the case for when we are on a duplicate branch.
            if(branch == None):
                instanceList = []
            else:
                for branchTuple in branch.keys():
                    #print('Searching tuple of class: ', branchTuple[0])
                    if(depth == target_depth):
                        #print("Found a match for the class ", className, " in the manager object ", self, ", the matched object was ", branchTuple[2])
                        instanceList.append(branchTuple[2])
                    #else:
                        #print("A non-matching object was found, ", branchTuple[2])
                for branchTuple in branch.keys():
                    tempList = self.getListOfInstancesAtDepth(target_depth=target_depth, depth=depth+1, traversalList=traversalList+[branchTuple], source=source)
                    instanceList = instanceList + tempList
        else:
            #print('source object does not exist in the object tree of manager object, returning empty list of objects.')
            instanceList = []
        return instanceList

    #Retrieves the source file for a given PolyTyped object for a given coding language, with the default set as python language.
    def getObjectTypingClassFile(self, className, language='py'):
        for objType in self.objectTyping:
            if(objType.className == className):
                #print('Found typing for object ', className, ' the typing object is ', objType)
                if(objType.sourceFiles != None and objType.sourceFiles != []):
                    #print(objType.sourceFiles)
                    for srcFile in objType.sourceFiles:
                        if(srcFile.extension == language):
                            return srcFile
        return None

    #{"sampleStringAttribute":{"EQUALS":("id-1234","sampleClassName")),"CONTAINS":("","AND","")}, "sampleRefAttribute":{"IN":["polariID-0", ...]}}
    def getListOfInstancesByAttributes(self, className, attributeQueryDict="*"):
        if(not className in self.objectTables.keys()):
            return {}
        #§51 addendum 2 — dict(...) is LOAD-BEARING, twice over.
        #The query engine narrows by pop()-ing the non-matches out of
        #the dict it is handed. This method used to hand it
        #self.objectTables[className] ITSELF, so *resolving a query*
        #permanently deleted every non-matching row from the live
        #object tree: a CRUDE DELETE resolving its target by
        #{"name": "x"} emptied the whole class (every sibling gone
        #from the next GET, and gone from disk on the next
        #persistTree). That is how the three demo AppPermissionProfile
        #rows were destroyed. The "*" branch is copied for the same
        #reason — callers narrow what they get back.
        allClassInstancesDict = self.objectTables[className]
        remainingInstances = dict(allClassInstancesDict)
        eliminatedInstances = {}
        if(attributeQueryDict == "*"):
            return dict(allClassInstancesDict)
        elif(type(attributeQueryDict).__name__ == "list" or type(attributeQueryDict).__name__ == "polariList"):
            remainingInstances = self.listConditionalRequirementsForQuery(className=className, comboMethod="AND",queryListSegment=attributeQueryDict, remainingInstancesDict=remainingInstances)
        elif(type(attributeQueryDict).__name__ == "dict"):
            remainingInstances = self.dictAttributeRequirementsForQuery(className=className, queryDictSegment=attributeQueryDict, remainingInstancesDict=remainingInstances)
        else:
            raise ValueError("attributeQuery value must be of type list or polariList, or a string containing *, instead it is ", attributeQueryDict)
        return remainingInstances

    #Pass in a query Segment containing a tuple with an AND or OR operator
    #in the middle.
    def listConditionalRequirementsForQuery(self, className, queryListSegment, remainingInstancesDict, comboMethod="AND"):
        if(not comboMethod in ["AND", "OR"]):
            errMsg = "Attempted to generate query utilizing incorrect value '" + comboMethod + "' in the first position of a tuple in a Conditional Requirements List, only the values AND & OR are allowed in those positions for a query."
            raise ValueError(errMsg)
        tempInstancesDict = None
        ListOfRemainingInstanceDictsForUnion = []
        for logicTuple in queryListSegment:
            if(type(logicTuple).__name__ == "tuple"):
                if(len(logicTuple) != 2 and logicTuple[0] in ["AND", "OR"]):
                    #At the base section, we assume it is an AND initially for the given list.
                    segmentType = type(logicTuple[1]).__name__
                    if(segmentType == "dict"):
                        tempInstancesDict = self.dictAttributeRequirementsForQuery(className=className, queryDictSegment=logicTuple[1], remainingInstancesDict=remainingInstancesDict)
                    elif(segmentType == "polariList" or segmentType == "list"):
                        tempInstancesDict = self.listConditionalRequirementsForQuery(className=className, comboMethod=logicTuple[0],queryListSegment=logicTuple[1], remainingInstancesDict=remainingInstancesDict)
                    else:
                        errMsg = "Found unexpected value '"+ logicTuple[1] +"' of type '"+ segmentType +"' in conditional requirement tuple"
                        raise ValueError(errMsg)
                    if(comboMethod == "AND"):
                        remainingInstancesDict = tempInstancesDict
                    elif(comboMethod == "OR"):
                        ListOfRemainingInstanceDictsForUnion.append(tempInstancesDict)
        #Returns using this method when OR Conditional is being applied.
        if(comboMethod == "OR"):
            unionedInstancesDict = {}
            for partialInstancesDict in ListOfRemainingInstanceDictsForUnion:
                for someId in partialInstancesDict.keys():
                    if(not someId in unionedInstancesDict):
                        unionedInstancesDict[someId] = partialInstancesDict[someId]
            return unionedInstancesDict
        #Return using this method when AND Conditional is being applied
        else:
            return remainingInstancesDict



    def dictAttributeRequirementsForQuery(self, className, queryDictSegment, remainingInstancesDict):
        print("Starting query execution using atributeQueryDict: ", queryDictSegment)
        attributeQueryDict = queryDictSegment
        remainingInstances = remainingInstancesDict
        eliminatedInstances = {}
        for someAttribute in attributeQueryDict:
            # Handle simple value format: {"id": "someValue"} -> treat as EQUALS
            # This allows frontend to use simplified query format
            attrValue = attributeQueryDict[someAttribute]
            if isinstance(attrValue, str):
                # Convert simple string value to EQUALS format
                attributeQueryDict[someAttribute] = {"EQUALS": attrValue}
            if("EQUALS" in attributeQueryDict[someAttribute]):
                querySegment = attributeQueryDict[someAttribute]["EQUALS"]
                querySegmentTyping = type(querySegment).__name__
                #print("Entered EQUALS section of Query.  QuerySegment is type ",querySegmentTyping," and has value: ", querySegment)
                if(querySegmentTyping == "str"):
                    #print("In str section")
                    #Scenario where it is expected for attribute of instance
                    #to be an exact instance of a type with an exact id value.
                    if(someAttribute == "id"):
                        #print("in id section")
                        if(querySegment in self.objectTables[className].keys()):
                            #print("querySegment found in objectTables")
                            #Find objects with the given attribute equal
                            for remainingInstanceId in remainingInstances.keys():
                            #    print("remaining Id: ", remainingInstanceId)
                                remainingInstanceMeetsCriteria = False
                                if(remainingInstanceId == querySegment):
                                    returnDict = {remainingInstanceId:self.objectTables[className][remainingInstanceId]}
                                    #print("ReturnDict = ", returnDict)
                                    return returnDict
                            #remainingInstanceMeetsCriteria = False
                            #remainingInstance = self.objectTables[querySegment][remainingInstanceId]
                            #if(hasattr(remainingInstance, someAttribute)):
                            #    referencedInstance = getattr(remainingInstance, someAttribute)
                            #    if(hasattr(referencedInstance, 'id')):
                            #        if(referencedInstance.Id == querySegment):
                            #            remainingInstanceMeetsCriteria = True
                                if(not remainingInstanceMeetsCriteria):
                                    #add to eliminated instances
                                    eliminatedInstances[querySegment] = self.objectTables[className][remainingInstanceId]
                    else:
                        #EQUALS on a NON-id attribute. This branch used to
                        #loop, set a local, print, and eliminate nothing —
                        #so every attribute query silently returned the
                        #whole table. Implemented the same way the CONTAINS
                        #branch below already does it: read the attribute
                        #off each instance and eliminate the non-matches.
                        #Compared as strings because query values arrive
                        #from a URL query string, where 6 and "6" are the
                        #same thing.
                        for remainingInstanceId in remainingInstances.keys():
                            remainingInstance = self.objectTables[className][remainingInstanceId]
                            remainingInstanceMeetsCriteria = False
                            if(hasattr(remainingInstance, someAttribute)):
                                attributeValue = getattr(remainingInstance, someAttribute)
                                if(attributeValue is not None and str(attributeValue) == querySegment):
                                    remainingInstanceMeetsCriteria = True
                            if(not remainingInstanceMeetsCriteria):
                                eliminatedInstances[remainingInstanceId] = remainingInstance
                else:
                    raise ValueError("Entered invalid type into EQUALS section of query.")
            #Remove eliminated instances from the remaining instances dict.
            if(len(eliminatedInstances) != 0):
                for someInstId in eliminatedInstances.keys():
                    remainingInstances.pop(someInstId)
                eliminatedInstances = []
            #
            if("CONTAINS" in attributeQueryDict[someAttribute]):
                print("Entered 'contains' segment of query.")
                querySegment = attributeQueryDict[someAttribute]["CONTAINS"]
                querySegmentTyping = type(querySegment).__name__
                if(querySegmentTyping == "str"):
                    print("In string section of CONTAINS")
                    #Find objects with the given attribute equal
                    for remainingInstanceId in remainingInstances.keys():
                        print("Analyzing for Id ", remainingInstanceId)
                        remainingInstanceMeetsCriteria = False
                        remainingInstance = self.objectTables[className][remainingInstanceId]
                        if(hasattr(remainingInstance, someAttribute)):
                            print("Found attribute in instance with CONTAINS: ", someAttribute, " with value: ", getattr(remainingInstance, someAttribute))
                            if(querySegment in getattr(remainingInstance, someAttribute)):
                                remainingInstanceMeetsCriteria = True
                        if(not remainingInstanceMeetsCriteria):
                            #add to eliminated instances
                            eliminatedInstances[remainingInstanceId] = remainingInstance
            #Remove eliminated instances from the remaining instances dict.
            if(len(eliminatedInstances) != 0):
                for someInstId in eliminatedInstances.keys():
                    remainingInstances.pop(someInstId)
                eliminatedInstances = []
            if("IN" in attributeQueryDict[someAttribute]):
                print("Entered 'IN' segment of query.")
                querySegment = attributeQueryDict[someAttribute]["IN"]
                querySegmentTyping = type(querySegment).__name__
                print("querySegment type is ", querySegmentTyping, " and it's value is ", querySegment)
                foundMatch = False
                if(querySegmentTyping == "list"):
                    for remainingInstanceId in remainingInstances.keys():
                        remainingInstanceMeetsCriteria = False
                        remainingInstance = self.objectTables[className][remainingInstanceId]
                        if not remainingInstanceId in querySegment:
                            eliminatedInstances[remainingInstanceId] = remainingInstance
                            print("Eliminating instances using dict: ", eliminatedInstances)
                            #Queue Id to be removed from remaining Ids.
                        else:
                            print("Found id", remainingInstanceId," in querySegment")
                #Remove eliminated instances from the remaining instances dict.
                if(len(eliminatedInstances.keys()) != 0):
                    for someInstId in eliminatedInstances.keys():
                        remainingInstances.pop(someInstId)
                    eliminatedInstances = []
        print("remainingInstancesDict = ", remainingInstances)
        return remainingInstances


    #
    def getListOfClassInstances(self, className, traversalList=[], source=None):
        if(source==None):
            source = self
        #else:
        #    return source.getListOfClassInstances(className=className, traversalList=traversalList, source=source)
        ids = self.getInstanceIdentifiers(source)
        sourceTuple = tuple([source.__class__.__name__, ids, source])
        instanceList = []
        tempList = []
        if(traversalList != None):
            branch = self.getBranchNode(traversalList = traversalList)
            #print('Retrieving Branch for traversal List \"', traversalList, '\" : ', branch)
            #Handles the case for when we are on a duplicate branch.
            if(branch == None):
                instanceList = []
            else:
                for branchTuple in branch.keys():
                    #print('Searching tuple of class: ', branchTuple[0])
                    if(branchTuple[0] == className and branchTuple[2].__class__.__name__ != "tuple"):
                        instanceList.append(branchTuple[2])
                    #else:
                        #print("A non-matching object was found, ", branchTuple[2])
                for branchTuple in branch.keys():
                    tempList = self.getListOfClassInstances(className=className, traversalList=traversalList+[branchTuple], source=source)
                    instanceList = instanceList + tempList
        else:
            #print('source object does not exist in the object tree of manager object, returning empty list of objects.')
            instanceList = []
        return instanceList

    #Creates a polyTypedObject instance for an object where the object is not
    #properly defined, then returns the new polyTypedObject.
    def makeDefaultObjectTyping(self, classInstance=None, classObj=None):
        #First, make sure to double check that the polyTyping does not already exist.
        if(classInstance != None):
            for someTypingObj in self.objectTyping:
                if(someTypingObj.className == classInstance.__class__.__name__):
                    return someTypingObj
        elif(classObj != None):
            for someTypingObj in self.objectTyping:
                if(someTypingObj.className == classObj.__name__):
                    return someTypingObj
        isBuiltinClass = False
        try:
            if(classInstance != None):
                classDefiningFile = inspect.getfile(classInstance.__class__)
            elif(classObj != None):
                classDefiningFile = inspect.getfile(classObj)
            else:
                print("Called \'makeDefaultObjectTyping\' without passing either a class instance or object for reference, no polyTypedObject could be generated.")
            filePath = os.path.dirname(classDefiningFile)
            pass
        except:
            print('Caught exception for retrieving file, thereby instance of type', classInstance.__class__.__name__ , ' with a value of ', classInstance,' must be a built-in class')
            isBuiltinClass = True
            pass
        if(isBuiltinClass):
            sourceFiles = []
        else:
            dotIndex = classDefiningFile.index(".")
            #Get final index of forward or backslash, if neither then set index to zero
            lastSlashIndex = classDefiningFile.rfind(isoSys.bootupPathSep())
            if(lastSlashIndex == -1):
                lastSlashIndex = 0
            classDefiningFile = classDefiningFile[0:dotIndex]
            fileName = classDefiningFile[lastSlashIndex+1:dotIndex]
            filePath = classDefiningFile[0:lastSlashIndex]
            pythonSourceFile = self.makeFile(name=fileName, extension='py', Path=filePath)
            sourceFiles = [pythonSourceFile]
            #print('Class file name: ', fileName)
        if(classInstance != None):
            classDefaultTyping = polyTypedObject(manager=self, sourceFiles=sourceFiles, className=classInstance.__class__.__name__, identifierVariables=['id'], sampleInstances=[classInstance])
            #return classDefaultTyping
        elif(classObj != None):
            classDefaultTyping = polyTypedObject(manager=self, sourceFiles=sourceFiles, className=classObj.__name__, identifierVariables=['id'], classDefinition=classObj)
            #return classDefaultTyping
        if(classInstance != None):
            if(classInstance.__class__.__name__ != 'list' and classInstance.__class__.__name__ != 'polariList'):
                classDefaultTyping.analyzeInstance(classInstance)
            else:
                for inst in classInstance:
                    classDefaultTyping.analyzeInstance(inst)
        self.objectTyping.append(classDefaultTyping)
        return classDefaultTyping

    

    #Returns True if the identifiers for the object are fully defined, meaning it can be added to the object tree and save properly.
    #Returns False if any identifiers are empty, indicating it is unfinished and will cause issues/conflicts if it were to be saved or placed in the object tree.
    def identifiersComplete(self, instance):
        idTuples = self.getInstanceIdentifiers(instance=instance)
        for idTup in idTuples:
            if(idTup[1] == None or idTup[1] == []):
                return False
        return True

    def getInstanceIdentifiers(self, instance):
        isValid = False
        obj = None
        if(instance.__class__.__name__ == 'treeObject' or instance.__class__.__name__ == 'managerObject'):
            isValid = True
        else:
            for parentObj in instance.__class__.__bases__:
                #print("Iterated Parent object in getInstanceIdentifiers: ", parentObj.__name__)
                if(parentObj.__name__ == "treeObject" or parentObj.__name__ == "managerObject" or parentObj.__name__ == "managedFile"):
                    isValid = True
        #If it is a valid object then we retrieve the object typing, otherwise we let it fail by not defining obj.
        if(isValid):
            obj = self.getObjectTyping(classInstance=instance)
        else:
            print("Invalid instance value sent to getInstanceIdentifiers: ", instance)
        if(obj == None):
            #print('No object found while getting instance identifiers')
            return None
        idVars = obj.identifiers
        #Compiles a dictionary of key-value pairs for the identifiers 
        identifiersDict = {}
        for id in idVars:
            try:
                identifiersDict[id] = getattr(instance,id)
            except AttributeError as error:
                print('For object ' + obj.__class__.__name__ + ' the list of identifiers is: ', idVars, 'Due to identifier missing, this error was thrown: ', error)
            listOfIdTuples = identifiersDict.items()
            identifiersTuplified = tuple(listOfIdTuples)
        return identifiersTuplified

    def getDuplicateInstanceTuple(self, instance):
            instanceTuple = self.getInstanceTuple(instance)
            path = self.getTuplePathInObjTree(instanceTuple)
            instanceTuple[2] = path
            return instanceTuple

    #Traverses the object tree to get a particular branch node by repeatedly accessing branches in-order according to the traversalList, 
    #which effectively acts as a path to the object acting as the branch
    def getBranchNode(self, traversalList):
        #print('Path passed in value: ', traversalList)
        branch = self.objectTree
        for tup in traversalList:
            #print("Traversing tuple in path: ", tup)
            branch = branch[tup]
        #print('Branch Found: ', branch)
        return branch

    def getInstanceTuple(self, instance):
            return tuple([type(instance).__name__, self.getInstanceIdentifiers(instance), instance])

    #Returns a dictionary of all tuples of an instance, including tuples with paths and None
    #as well as the original.
    def getAllTuplesOfInstance(self, instanceTuple, traversalList=[]):
        pathDict = {"original":[],"noneDuplicates":[],"pathDuplicates":[]}
        branch = self.getBranchNode(traversalList = traversalList)
        #Handles the case where no further branches exist, meaning, it is currently on a duplicate Node.
        if(branch == None):
            return None
        path = None
        for branchTuple in branch.keys():
            if branchTuple[0] == instanceTuple[0] and branchTuple[1] == instanceTuple[1]:
                if(type(branchTuple[2]) == tuple):
                    pathDict["pathDuplicates"] = pathDict["pathDuplicates"] + [traversalList]
                elif(branchTuple[2] == None):
                    pathDict["noneDuplicates"] = pathDict["noneDuplicates"] + [traversalList]
                else:
                    pathDict["original"] = pathDict["original"] + [traversalList]
                return traversalList
        branchPathDict = {}
        for branchTuple in branch.keys():
            branchPathDict = self.getAllTuplesOfInstance(traversalList=traversalList+[branchTuple],instanceTuple=instanceTuple)
            pathDict["original"] = pathDict["original"] + branchPathDict["original"]
            pathDict["noneDuplicates"] = pathDict["noneDuplicates"] + branchPathDict["noneDuplicates"]
            pathDict["pathDuplicates"] = pathDict["pathDuplicates"] + branchPathDict["pathDuplicates"]
        return pathDict

    #Will go through every dictionary in the object tree and return branching depth of the tuple
    #if the tuple exists within the tree.
    def getTuplePathInObjTree(self, instanceTuple, traversalList=[]):
        #if(traversalList==[]):
        #    print('Trying to find Tuple match in Object Tree for tuple: ')
        #    print(instanceTuple)
        branch = self.getBranchNode(traversalList = traversalList)
        #Handles the case where no further branches exist, meaning, it is currently on a duplicate Node.
        if(branch == None):
            return None
        path = None
        #print('Branch to be searched: ', branch)
        for branchTuple in branch.keys():
            if branchTuple[0] == instanceTuple[0] and branchTuple[1] == instanceTuple[1]:
                #Case of a dup;icate match, where the path to the original is in the third position.
                if(type(branchTuple[2]) == tuple):
                    #print('Found tuple match!')
                    #if(branchTuple[2] != [] and branchTuple[2] != None):
                    #    print("Returning non-empty path! - ", branchTuple[2])
                    return branchTuple[2]
                #Case of an exact match.
                elif(branchTuple[2] == instanceTuple[2]):
                    #print("Found an exact match in the tree for instance: ", instanceTuple[2])
                    #if(traversalList != [] and traversalList != None):
                    #    print("Returning non-empty path! - ", traversalList)
                    traversalList = traversalList + [branchTuple]
                    return traversalList
                #print('Found tuple match!')
                #print(traversalList)
                #return traversalList
        for branchTuple in branch.keys():
            path = self.getTuplePathInObjTree(traversalList=traversalList+[branchTuple],instanceTuple=instanceTuple)
            if(path != None):
                #if(path != [] and path != None):
                #    print("Returning non-empty path! - ", path)
                return path
        #if(traversalList == []):
        #    print('Tuple not found in tree!')
        #    print(instanceTuple)
        #if(path != [] and path != None):
        #    print("Returning non-empty path! - ", path)
        return path

    #Will go through every dictionary in the object tree and return branching depth of the tuple
    #if the tuple exists within the tree.
    def getAllPathsForTupleInObjTree(self, instanceTuple, traversalList=[], allPaths=[]):
        branch = self.getBranchNode(traversalList = traversalList)
        #Handles the case where no further branches exist, meaning, it is currently on a duplicate Node.
        if(branch == None):
            return allPaths
        #print('Branch to be searched: ', branch)
        for branchTuple in branch.keys():
            if branchTuple[0] == instanceTuple[0] and branchTuple[1] == instanceTuple[1]:
                allPaths.append(traversalList + [branchTuple])
        for branchTuple in branch.keys():
            allPaths = self.getAllPathsForTupleInObjTree(traversalList=traversalList+[branchTuple],instanceTuple=instanceTuple, allPaths=allPaths)
        #if(traversalList == []):
        #    print('Tuple not found in tree!')
        #    print(instanceTuple)
        #if(path != [] and path != None):
        #    print("Returning non-empty path! - ", path)
        return allPaths

    #Access a single object instance as a node, and checks each typingObject to see what variables
    #that object has which may hold instances of other objects as either a instance or list of
    #instances, then returns all branches seperated into 3 categories "new","old", or "duplicates".
    #new: A branch with this class-identifiers combination does not exist in the tree at all.
    def getBranches(self, traversalList):
        branch = self.getBranchNode(traversalList=traversalList)
        #got branch node
        curTuple = traversalList[len(traversalList)-1]
        #Gets the name for the class of this branch from the tuple.
        classOfBranch = curTuple[0]
        oldBranches = []
        newBranches = []
        branchTuples = []
        duplicateBranchTuples = []
        #Goes through each object type used on the application and creates tuples
        for polyObj in self.objectTyping:
            if classOfBranch in polyObj.objectReferencesDict:
                #In polyObj 'polyObj.className' potential references exist for this object.
                #Here, we get each variable that is a reference or a list of references to a
                #particular type of object.
                for varName in polyObj.objectReferencesDict[classOfBranch]:
                    try:
                        value = getattr(curTuple[2], varName)
                    except:
                        print('Object References dictionary for object ', classOfBranch,': ', polyObj.objectReferencesDict)
                        print('trying to get value ', varName, ' from an instance ', curTuple[2], ' in polyObj ', polyObj.className, ' but attribute does not exist on object.')
                    #if(value == None or value == []):
                        #print(varName + ' is an empty variable for object ' + classOfBranch)
                    if( (type(value) == list or type(value).__name__ == "polariList") and not (value == None or value == [])):
                        #print('Entering variable with list: ' + varName)
                        #Adding a list of objects
                        for inst in value:
                            if(type(inst).__name__ == polyObj.className and self.identifiersComplete(inst)):
                                ids = self.getInstanceIdentifiers(inst)
                                instPath = self.getTuplePathInObjTree(instanceTuple=tuple([polyObj.className, ids, inst]))
                                if instPath == traversalList:
                                    oldBranches.append(tuple([polyObj.className, ids, inst]))
                                if instPath == None:
                                    newBranches.append( tuple([polyObj.className, ids, inst]) )
                                else:
                                    duplicateBranchTuples.append( tuple([polyObj.className, ids, tuple(instPath)]) )
                    else:
                        if(type(value).__name__ == polyObj.className and self.identifiersComplete(value)):
                            #Adding one object
                            ids = self.getInstanceIdentifiers(value)
                            valuePath = self.getTuplePathInObjTree(instanceTuple=tuple([polyObj.className, ids, value]))
                            if(valuePath == traversalList):
                                #as an old Branch
                                oldBranches.append( tuple([polyObj.className, ids, value])) 
                            elif(valuePath == None):
                                #as a new Branch
                                newBranches.append( tuple([polyObj.className, ids, value]))
                            else:
                                #as a duplicate branch
                                duplicateBranchTuples.append( tuple([polyObj.className, ids, tuple(valuePath)]) )
        return {"newBranches":newBranches,"oldBranches":oldBranches,"duplicates":duplicateBranchTuples}

    def makeObjectTree(self, traversalList=None, baseTuple=None):
        #print('making tree')
        if(traversalList == None or baseTuple== None):
            baseTuple=tuple([type(self).__name__, self.getInstanceIdentifiers(self), self])
            traversalList=[baseTuple]
            self.objectTree = {baseTuple:{}}
            #print('Tree Base Setup, getting Branches.')
        branchingDict = self.getBranches(traversalList)
        #print('Got Branches.')
        newBranches = branchingDict['newBranches']
        oldBranches = branchingDict['oldBranches']
        duplicates = branchingDict['duplicates']
        #When a new Branch has had all of it's sub-branches fully flushed out, it will be put
        #into the completeBranches list and removed from the newBranches list.
        completeBranches = []
        #When a duplicate is found, the duplicate and the current 'legitimate' reference will be
        #compared.  If the new duplicate has a branching depth less than the current existing
        #reference, then the new duplicate will replace the original.  After the comparison and
        #potential replacement, the duplicate is removed from duplicates and into accDuplicates
        #or rplDuplicates, if it had replaced a previously existing branch.
        accDuplicates = []
        rplDuplicates = []
        completionCount = 0
        iscomplete = False
        branchPulseComplete = False
        #print('before loop')
        while branchPulseComplete == False:
            if(newBranches != []):
                self.addNewBranch(traversalList=traversalList, branchTuple=newBranches[0])
                iscomplete = self.makeObjectTree(traversalList=traversalList+[newBranches[0]], baseTuple=baseTuple)
                if(iscomplete):
                    completionCount += 1
                newBranches.remove(newBranches[0])
            if(oldBranches != []):
                iscomplete = self.makeObjectTree(traversalList=traversalList+[oldBranches[0]], baseTuple=baseTuple)
                if(iscomplete):
                    completionCount += 1
                oldBranches.remove(oldBranches[0])
            if(duplicates != []):
                originalPath = self.getTuplePathInObjTree(instanceTuple=duplicates[0])
                #print("originalPath: ")
                #print(originalPath)
                #print("traversalPath: ")
                #print(traversalList)
                #If the newly generated Duplicate has a lower branching depth than the original,
                #then we replace the original with the new path.
                if(len(originalPath) > len(traversalList)):
                    self.replaceOriginalTuple(self, originalPath=originalPath, newPath=traversalList+[duplicates[0]], newTuple=duplicates[0])
                    iscomplete = self.makeObjectTree(traversalList=traversalList+[duplicates[0]], baseTuple=baseTuple)
                    if(iscomplete):
                        completionCount += 1
                    rplDuplicates.append(duplicates[0])
                if(len(originalPath) <= len(traversalList)):
                    self.addDuplicateBranch(traversalList=traversalList, branchTuple=duplicates[0])
                    completionCount += 1
                duplicates.remove(duplicates[0])
            if(newBranches == [] and oldBranches == [] and duplicates == []):
                branchPulseComplete = True
                #If it is the base of the tree, loop runs until all branches are complete.
                #Otherwise, after one branch pulse, everything is returned.
                if(traversalList != [tuple([type(self).__name__, self.getInstanceIdentifiers(self), self])]):
                    return False
                #Check to see if all branches are complete. 
        #print('Object Tree: ')
        #print(self.objectTree)
        return True

    #Accesses a branch node and adds a sub-branch to it, if the sub-branch does not already exist.
    def addNewBranch(self, traversalList, branchTuple=None, instance=None):
        #if(len(traversalList) > 2):
        #    print("Trying to add new branch using traversalList of depth 3!! -> ", traversalList)
        #else:
            #print("Encountered instance being added", instance, " which is missing an id.") 
        if(instance != None):
            branchTuple = self.getInstanceTuple(instance)
        elif(branchTuple != None):
            instance = branchTuple[2]
        if(instance == None):
            print("Instance passed was none")
        #Overwrites the traversal list in the case where the branch has already been defined.
        if(hasattr(instance, "branch")):
            if(instance.branch != None):
                parentBranchTuple = self.getInstanceTuple(instance.branch)
                traversalList = self.getTuplePathInObjTree(instanceTuple=parentBranchTuple)
        branchNode = self.getBranchNode(traversalList)
        branchingInstance = None
        try:
            if(traversalList != []):
                branchingInstance = traversalList[len(traversalList) - 1]
        except Exception:
            print("Error: In addNewBranch function, attempted to add new branch which returned invalid Node caused using invalid traversal list - ", traversalList)
        if(hasattr(instance, "manager")):
            if(instance.manager == self):
                pass
            elif(instance.manager == None):
                instance.manager = self
            else:
                instance.manager = self
                #TODO write code to delete branch from other manager and copy to this manager.
        if(hasattr(instance, 'id') and hasattr(self, "objectTables")):
            if(instance.id != None):
                key = instance.__class__.__name__
                if(key in self.objectTables):
                    self.objectTables[key][instance.id] = instance
                else:
                    self.objectTables[key] = {}
                    self.objectTables[key][instance.id] = instance
                # §51 addendum 3 — a create bumps the generation and
                # cancels any tombstone for the same key: an id that
                # came back is live and must be written.
                try:
                    self.noteTreeMutation(key, instance.id)
                except Exception:
                    pass
            else:
                instance.makeUniqueIdentifier()
                print("New instance id: ", instance.id)
                print("Adding Instance to tree but it has an id with value None.")
        if(hasattr(instance, "branch") and branchingInstance != None and traversalList):
            if(instance.branch == traversalList[len(traversalList) - 1]):
                pass
            elif(instance.branch == None):
                instance.branch = traversalList[len(traversalList) - 1]
        if(traversalList and traversalList[len(traversalList) - 1] != branchTuple):
            newTraversalList = traversalList + [branchTuple]
        if(traversalList == []):
            #if(type(instance).__name__ == "treeBranchObject"):
            #    print("Attching treeBranchObject at base of tree?")
            self.objectTree[branchTuple] = {}
        elif(branchNode.get(branchTuple) == None):
            #print("Adding new node in addNewBranch on sub-path's tuple: ", traversalList[len(traversalList) - 1])
            branchNode[branchTuple] = {}

    #Accesses a branch node and adds an empty duplicate sub-branch, which contain identifiers and
    #the path to it's actual branch in the third element of it's tuple.
    def addDuplicateBranch(self, traversalList, branchTuple):
        branchNode = self.getBranchNode(traversalList)
        if(branchNode.get(branchTuple) == None):
            branchNode[branchTuple] = None

    #Places a duplicate tuple in the node's original location and re-locates the
    #main node which branches.
    def replaceOriginalTuple(self, originalPath, newPath, newTuple):
        #Get the new branch where this tuple is now going to rest
        newBranch = self.getBranchNode[newPath]
        originalBranch = self.getBranchNode[originalPath]
        originalTuple = None
        for branchTuple in originalBranch.keys():
            if(branchTuple[0]==newTuple[0] and branchTuple[1]==newTuple[1]):
                originalTuple = branchTuple
                break
        #Bring over all of the sub-branches that were attached to it to the new path.
        newBranch[originalTuple] = self.getBranchNode[originalPath+[originalTuple]]
        #Get the original path that the tuple was resting on.
        originalNode = self.getBranchNode[originalPath]
        #Remove the tuple and all of it's sub-branches which have already been moved.
        originalNode.remove(originalTuple)
        #Replace the tuple on the old branch with a 'duplicateTuple' that references the new path.
        replacementTuple = tuple([originalTuple[0], originalTuple[1], originalPath])
        originalNode[replacementTuple] = None

    #Adds all of the basic objects that are necessary for the application to run, and accounts for
    #all of their identifiers.
    def primePolyTyping(self, identifierVariables=['id']):
        mainDirPath = os.getcwd()
        fileSlash = isoSys.bootupPathSep()
        source_Polari = self.makeFile(name='definePolari', extension='py', Path=mainDirPath + fileSlash + "polariAI")
        source_dataStream = self.makeFile(name='dataStreams', extension='py', Path=mainDirPath + fileSlash + "polariApiServer")
        source_remoteEvent = self.makeFile(name='remoteEvents', extension='py', Path=mainDirPath + fileSlash + "polariApiServer")
        source_managedUserInterface = self.makeFile(name='managedUserInterface', extension='py', Path=mainDirPath + fileSlash + "polariFrontendManagement")
        source_managedFile = self.makeFile(name='managedFiles', extension='py', Path=mainDirPath + fileSlash + "polariFiles")
        source_polariUser = self.makeFile(name='polariUser', extension='py', Path=mainDirPath + fileSlash + "accessControl")
        source_polariUserGroups = self.makeFile(name='polariUserGroup', extension='py', Path=mainDirPath + fileSlash + "accessControl")
        #managedApp and browserSourcePage share the same source file.
        source_managedAppANDbrowserSourcePage = self.makeFile(name='managedApp', extension='py', Path=mainDirPath + fileSlash + "polariFrontendManagement")
        source_managedDatabase = self.makeFile(name='managedDB', extension='py', Path=mainDirPath + fileSlash + "polariDBmanagement")
        source_dataChannel = self.makeFile(name='dataChannels', extension='py', Path=mainDirPath + fileSlash + "polariFiles")
        source_managedExecutable = self.makeFile(name='managedExecutables', extension='py', Path=mainDirPath + fileSlash + "polariFiles")
        source_polariServer = self.makeFile(name='polariServer', extension='py', Path=mainDirPath + fileSlash + "polariApiServer")
        #polyTyped Object and variable are both defined in the same source file
        source_polyTypedObject = self.makeFile(name='polyTyping', extension='py', Path=mainDirPath + fileSlash + "polariDataTyping")
        source_polyTypedVars = self.makeFile(name='polyTypedVars', extension='py', Path=mainDirPath + fileSlash + "polariDataTyping")
        source_polariCRUDE = self.makeFile(name='polariCRUDE', extension='py', Path=mainDirPath + fileSlash + "polariApiServer")
        source_polariAPI = self.makeFile(name='polariAPI', extension='py', Path=mainDirPath + fileSlash + "polariApiServer")
        self_fileInst = inspect.getfile(self.__class__)
        self_completepath = os.path.abspath(self_fileInst)
        self_fileName = isoSys.bootupPathStem(self_completepath)
        self_path = isoSys.bootupPathDir(self_completepath)
        source_self = self.makeFile(name=self_fileName, extension='py', Path=self_path)
        #print("source complete path: ", self_completepath)
        #print("source_self file name = ", self_fileName)
        #print("source_self file path = ", self_path)
        self.objectTyping = [
            polyTypedObject(sourceFiles=[source_self], className=type(self).__name__, identifierVariables = identifierVariables, objectReferencesDict={}, manager=self),
            polyTypedObject(sourceFiles=[source_polyTypedVars], className='polyTypedVariable', identifierVariables = ['name','polyTypedObj'], objectReferencesDict={'polyTypedObject':['polyTypedVars']}, manager=self, baseAccessDict={"R":{"polyTypedVariable":"*"}}, basePermDict={"R":{"polyTypedVariable":"*"}}, kwRequiredParams=[], kwDefaultParams=[]),
            polyTypedObject(sourceFiles=[source_Polari], className='Polari', identifierVariables = ['id'], objectReferencesDict={}, manager=self, kwRequiredParams=[], kwDefaultParams=[]),
            polyTypedObject(sourceFiles=[source_dataStream], className='dataStream', identifierVariables = ['id'], objectReferencesDict={'managedApp':['dataStreamsToProcess','dataStreamsRequested','dataStreamsAwaitingResponse']}, manager=self, kwRequiredParams=["source"], kwDefaultParams=["channels", "sinkInstances", "recurring"]),
            polyTypedObject(sourceFiles=[source_remoteEvent], className='remoteEvent', identifierVariables = ['id'], objectReferencesDict={'managedApp':['eventsToProcess','eventsToSend','eventsAwaitingResponse']}, manager=self, kwRequiredParams=[], kwDefaultParams=["eventName", "source", "sink", "channels"]),
            polyTypedObject(sourceFiles=[source_managedUserInterface], className='managedUserInterface', identifierVariables = ['id'], objectReferencesDict={'managedApp':['UIs']}, manager=self, kwRequiredParams=[], kwDefaultParams=["hostApp", "launchMethod"]),
            polyTypedObject(sourceFiles=[source_managedFile], className='managedFile', identifierVariables = ['name','extension','Path'], objectReferencesDict={'managedApp':['AppFiles']}, manager=self, kwRequiredParams=[], kwDefaultParams=["name", "Path", "extension"]),
            polyTypedObject(sourceFiles=[source_managedAppANDbrowserSourcePage], className='managedApp', identifierVariables = ['name'], objectReferencesDict={'managedApp':['subApps']}, manager=self, kwRequiredParams=[], kwDefaultParams=["name", "displayName", "Path", "manager"]),
            polyTypedObject(sourceFiles=[source_managedAppANDbrowserSourcePage], className='browserSourcePage', identifierVariables = ['name','Path'], objectReferencesDict={'managedApp':['landingSourcePage','sourcePages']}, manager=self, kwRequiredParams=[], kwDefaultParams=[ "name", "sourceHTMLfile", "supportFiles", "supportPages"]),
            polyTypedObject(sourceFiles=[source_managedDatabase], className='managedDatabase', identifierVariables = ['name','Path'], objectReferencesDict={'managedApp':['DB']}, manager=self, kwRequiredParams=[], kwDefaultParams=[ "name", "manager", "DBurl", "DBtype", "tables", "inRAM"]),
            polyTypedObject(sourceFiles=[source_dataChannel], className='dataChannel', identifierVariables = ['name','Path'], objectReferencesDict={'polariServer':['serverChannel'],'managedApp':['serverChannel','localAppChannel']}, manager=self, kwRequiredParams=["manager"], kwDefaultParams=[ "name", "Path"]),
            polyTypedObject(sourceFiles=[source_managedExecutable], className='managedExecutable', identifierVariables = ['name', 'extension','Path'], objectReferencesDict={}, manager=self, kwRequiredParams=[], kwDefaultParams=["name", "extension", "Path", "manager"]),
            polyTypedObject(sourceFiles=[source_polyTypedObject], className='polyTypedObject', identifierVariables = ['className'], objectReferencesDict={self.__class__.__name__:['objectTyping'],'polyTypedVariable': ['polyTypedVars']}, manager=self, baseAccessDict={"R":{"polyTypedObject":"*"}}, basePermDict={"R":{"polyTypedObject":"*"}}, kwRequiredParams=["className", "manager"], kwDefaultParams=["objectReferencesDict","sourceFiles","identifierVariables", "variableNameList", "baseAccessDict", "basePermDict", "classDefinition", "sampleInstances", "kwRequiredParams", "kwDefaultParams"]),
            polyTypedObject(sourceFiles=[source_polariServer], className='polariServer', identifierVariables = ['name', 'id'], objectReferencesDict={}, manager=self, baseAccessDict={"R":{"polariServer":"*"}}, basePermDict={"R":{"polariServer":"*"}}, kwRequiredParams=[], kwDefaultParams=[ "name", "displayName", "hostSystem", "serverChannel", "serverDataStream"]),
            polyTypedObject(sourceFiles=[source_polariUser], className='User', identifierVariables = ['id'], objectReferencesDict={self.__class__.__name__:['usersList']}, manager=self, baseAccessDict={"R":{"User":"*"}}, basePermDict={"R":{"User":"*"}}, kwRequiredParams=[], kwDefaultParams=[ "username", "password", "unregistered"]),
            polyTypedObject(sourceFiles=[source_polariUserGroups], className='UserGroup', identifierVariables = ['id'], objectReferencesDict={self.__class__.__name__:['userGroupsList']}, manager=self, baseAccessDict={"R":{"UserGroup":"*"}}, basePermDict={"R":{"UserGroup":"*"}}, kwRequiredParams=["name"], kwDefaultParams=["assignedUsers", "userMembersQuery", "permissionSets"]),
            polyTypedObject(sourceFiles=[source_polariAPI], className='polariAPI', identifierVariables = ['id'], objectReferencesDict={"polariServer":['']}, manager=self, baseAccessDict={"R":{"polariAPI":"*"}}, basePermDict={"R":{"polariAPI":"*"}}, kwRequiredParams=["apiName", "polServer"], kwDefaultParams=["minAccessDict", "maxAccessDict", "minPermissionsDict", "maxPermissionsDict",  "eventAPI", "eventObject", "event"]),
            polyTypedObject(sourceFiles=[source_polariCRUDE], className='polariCRUDE', identifierVariables = ['id'], objectReferencesDict={"polariServer":['crudeObjectsList']}, manager=self, baseAccessDict={"R":{"polariCRUDE":"*"}}, basePermDict={"R":{"polariCRUDE":"*"}}, kwRequiredParams=["apiObject", "polServer"], kwDefaultParams=[])
        ]
        #Goes through the objectTyping list to make sure that the object
        #that is 'self' was accounted for, adds a default typing if not.
        selfIsTyped = False
        for objTyp in self.objectTyping:
            if(objTyp.className == type(self).__name__):
                self.makeDefaultObjectTyping(objTyp)
                selfIsTyped = True
            if(objTyp.className == 'polyTypedObject'):
                for typingInst in self.objectTyping:
                    objTyp.analyzeInstance(typingInst)
                for typingInst in self.objectTyping:
                    for typedVar in typingInst.polyTypedVars:
                        objTyp.analyzeInstance(typedVar)
        if not selfIsTyped:
            source_self = self.makeFile(name=self.__class__.__module__, extension='py')
            self.addObjTyping(sourceFiles=[source_self], className=type(self).__name__, identifierVariables=identifierVariables, objectReferencesDict={})
            #self.makeDefaultObjectTyping(objTyp)

    def addObjTyping(self, sourceFiles, className, identifierVariables, objectReferencesDict={}):
        foundObj = False
        for objTyp in self.objectTyping:
            if(objTyp.className == className):
                foundObj = True
        if(not foundObj):
            newTypingObj = polyTypedObject(sourceFiles=sourceFiles, className=className, identifierVariables=identifierVariables, objectReferencesDict=objectReferencesDict, manager=self)
        

    def makeFile(self, name=None, extension=None, Path = None):
        #print('Entered makefile function')
        if extension in fileExtensions:
            newFile = managedFile(name=name, extension=extension, Path = Path, manager=self)
        elif extension in picExtensions:
            newFile = managedImage(name=name, extension=extension, Path = Path, manager=self)
        elif extension in dataBaseExtensions:
            newFile = managedDatabase(name=name, Path = Path, manager=self)
        elif extension in dataCommsExtensions:
            newFile = dataChannel(name=name, Path = Path, manager=self)
        elif extension in executableExtensions:
            newFile = managedExecutable(name=name, extension=extension, Path = Path, manager=self)
        newFile.openFile()
        (self.managedFiles).append(newFile)
        return newFile

    #In the case where this object is a Subordinate Object tree,
    #it should reference the highest order manager to establish it's id.
    def makeUniqueIdentifier(self, N=9):
        import random
        if(self.manager == None):
            self.id = None
            return
        else:
            idString = ''
            for i in range(0,N):
                num = random.randint(0,63)
                idString += numToBase64(num = num)
            if(not idString in self.idList):
                self.id = idString
                (self.idList).append(idString)
                return
            else:
                self.id = self.makeUniqueIdentifier(self, N=N+1)
                return
        

    def numToBase64(self, num):
        byteNum = num.encode('ascii')
        b64Num = base64.b64encode(byteNum)
        return b64Num


    #Types of operations on queries that can narrow down search criteria.
    #Strict criteria run first because they narrow down options more quickly most consistently.
    #relational criteria run second because they often narrow down options more than a subSet operation.
    #subSet criteria run last because they 
    #strict criteria (very restrictive) - Narrows to instances which carry only one specific value for a var.
    #relational criteria (variably restrictive) - Narrows to instances which are determined to have a relation (Immediate connection through Object Tree) with a specified object.
    #subSet criteria (less restrictive) - Narrows all instances down to a subset of possibilities of itself based on criteria.
    #STRICT OPERATION TYPES TABLE
    #max - gets instances in tree holding the maximum numeric value for that variable.
    #min - gets instances in tree holding the minimum numeric value for that variable.
    # == - gets instances where the variable has the exact value entered.
    # SUBSET CRITERIA TYPES TABLE
    # >,<,>=,<= - gets instances in tree based on numeric value in comparison to a specified value being compared.
    #%+ - gets instances which have a post-fix matching the given specifier, and may have anything following that.
    #+% - gets instances which have a pre-fix matching the given specifier
    #+%+ - gets instances where any portion of the variables value matches the specifier
    strictOperationTypes = [("max"),("min"),("==","var")]
    WITHrelationalOperationTypes = [("hasChildren","subQuery"),("hasParents","subQuery")]
    WHERErelationalOperationTypes = [("var","contains")]
    subSetOperationTypes = [("var","%","var"),(">","var"),("<","var"),(">=","var"),("<=","var"),("%","var"),("var","%")]
    WITHOperationTypes = strictOperationTypes + subSetOperationTypes
    specialCharacters = ["=",">","<"]
    orderingCharacters = [",","[","]","(",")",":"]
    #This function's only purpose is to retrieve instances from the system, and to give the system/user the ability to specify most any specific circumstance or criteria 
    #which one might want to use in order to narrow down their search for a specific set of instances,
    #as well as allowing them to chain criteria as much as desired, allowing maximum freedom.
    #SELECT section - If this section exists, the overall query will return a formatted json dictionary containing all converted objects with the specified variables included.
    #Example complex Object Tree query: queryString=
    #"[SELECT * FROM testObj WITH { id:(max), testVar:(=None), name:(a%c%), objList:( contains[ secondTestObj WITH { name:(='name') } ] ) } WHERE hasChildren:[ secondTestObj ]")
    #This would return a json dictionary of testObj
    def queryObjectTree(self, queryString): 
        curType = None
        idName = None
        #make all letters in the query lowercase to ensure uniformity.
        queryString = queryString.lower()
        queryStartIndex = queryString.find('[')
        queryEndIndex = queryString.rfind(']')
        queryString = queryString.substring(queryStartIndex + 1, queryEndIndex - 1)
        #if()
        SELECTstring = ""
        FROMstring = ""
        WITHstring = ""
        WHEREstring = ""
        tempTuple = []
        tuplesList = []
        strictCommands = []
        subSetCommands = []
        subQueries = []
        relationalCommands = []
        varQuery = {}
        #Parsing Commands and putting them in appropriate order
        for objType in (self.manager).objectTyping:
            if(objType.className == className):
                curType = objType
                break
        if(curType == None):
            print("Object Type (Polytyping Object) not defined on the given manager object for type - ", curType)
            return
        #Parse through and eliminate all spaces, then get variable query sets
        i = 0
        varName = None
        cmdFound = False
        #Go through the query and convert the query into a list of query commands
        #sorted into strict, subSet, and relational sections, and assign a specific
        #variable to perform each operation on and specified variables to utilize within
        #the operation to narrow down allowed values.
        curVar = None
        while i < len(queryString):
            cmdFound = False
            #Skip over any spaces
            if(queryString[i] == ' '):
                continue
            #A variable has been loaded and now we are iterating through criteria that must be met or analyzed in regards to that specific variable.
            elif(curVar != None):
                if(queryString[i]==')'):
                    varDict['criteriaEndIndex'] = i
                    curVar == None
                    continue
                for cmdTuple in WITHOperationTypes:
                    if(cmdTuple[0] == 'var'):
                        cmd = cmdTuple[1]
                    else:
                        cmd = cmdTuple[0]
                    j = 0
                    while j < len(cmd):
                        if((cmd)[j:j+1] == queryString[i+j]):
                            if(j == len(cmd) - 1):
                                if(queryString[i:i+j] in strictOperationTypes):
                                    strictCommands.append( tuple([]) )
                                elif(queryString[i:i+j] in subSetOperationTypes):
                                    subSetCommands.append( tuple([]) )
                                elif(queryString[i:i+j] in relationalOperationTypes):
                                    relationalCommands.append( tuple([]) )
                                else:
                                    print('Error: Could not find type for command.')
                                cmdFound = True
                                i = i + j
                                break
                        else:
                            break
                        j += 1
            #looks to see if this may be the first character of a command
            elif(curVar == None):
                foundKeyChar = False
                j = 0
                while (not foundKeyChar) or i+j < len(queryString):
                    if(queryString[i+j] in orderingCharacters):
                        if(queryString[i+j:i+j+2] == ":("):
                            #Get the word before this ':', which should be the variable name, load it onto varName.
                            k = 0
                            endSpaceIndexes = []
                            wordStartFound = False
                            lowestSpcIndex = None
                            while not wordStartFound:
                                if(queryString[i+j-k] == ' '):
                                    if(k == 1):
                                        lowestSpcIndex = k
                                    elif(k == lowestSpcIndex+1):
                                        lowestSpcIndex = k
                                elif(queryString[i+j-k] == '[' or ','):
                                    l = 1
                                    while(i+j-k+l):
                                        if(queryString[i+j-k+l]!=' '):
                                            wordStartFound = True
                                            startIndex= i+j-k+l
                                        l+=1
                                k+=1
                            varDict = {'varName':queryString[startIndex:i+j-(lowestSpcIndex+1)],'queryCriteriaCount':0,'criteriaStartIndex':i+j+2,'criteriaEndIndex':None}
                            varName = queryString[i:i+j-1]
                            i = (i+j+2)
                            break
                    j += 1
        if(not cmdFound):
            i += 1

    def parseSelect(startIndex, endIndex, queryString):
        selectionsDict = {}
        if(endIndex <= len(queryString)):
            i = startIndex
            while i < endIndex:
                #Skips through spaces that are not important in terms of notation
                if(queryString[i] == ' '):
                    i += 1
                    continue
                #catches notation within the query which would indicate a subquery, calculates
                #the logical equivolent WHERE operations based on the WHERE operations of the current
                #query.
                elif(queryString[i] == '['):
                    closerIndex = None
                    while i < endIndex and closerIndex==None:
                        if(queryString[i] == ']'):
                            closerIndex = i
                        i += 1
                
        return selectionsDict