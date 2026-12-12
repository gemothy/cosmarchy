/* Run only inside a disposable namespace with simulated GPS hardware. */
extern int hal2mnl_gps_init(void),hal2mnl_gps_start(void),hal2mnl_gps_stop(void),hal2mnl_gps_cleanup(void);
extern unsigned sleep(unsigned);
extern int write(int,const void *,unsigned);
extern void _exit(int);
#define note(msg) write(1,msg "\n",sizeof(msg))
void _start(void) {
    extern int fork(void), execv(const char *,char *const *);
    int pid=fork();
    if (pid<0) _exit(3);
    if (!pid) {
        char *args[]={"/vendor/bin/mnld",0};
        execv(args[0],args);
        _exit(4);
    }
    sleep(13);
    note("init");
    if (hal2mnl_gps_init()<0) { note("init error"); _exit(1); }
    sleep(1);
    note("start");
    if (hal2mnl_gps_start()<0) { note("start error"); _exit(2); }
    sleep(27);
    note("stop");
    hal2mnl_gps_stop();
    sleep(1);
    hal2mnl_gps_cleanup();
    note("done");
    _exit(0);
}
