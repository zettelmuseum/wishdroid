/*
 * WishDroid SDL command registration shim.
 *
 * The bundled Tk 9.1 SDL backend contains TkInitSdltkCmd(), but the
 * tkWindow.c command table in the prebuilt libtk.so omitted the lazy-init
 * entry for "sdltk". Call the existing initializer from tk.tcl once Tk_Init
 * has created the main window. The pointer passed as clientData matches the
 * original PASSMAINWINDOW command-table contract.
 */
typedef struct Tcl_Interp Tcl_Interp;
typedef void *Tk_Window;
typedef void *ClientData;

extern Tk_Window Tk_MainWindow(Tcl_Interp *interp);
extern int TkInitSdltkCmd(Tcl_Interp *interp, ClientData clientData);

__attribute__((visibility("default")))
int
Wishdroid_sdlinit_Init(Tcl_Interp *interp)
{
    Tk_Window mainWindow = Tk_MainWindow(interp);

    if (mainWindow == (Tk_Window) 0) {
        return 1; /* TCL_ERROR */
    }
    return TkInitSdltkCmd(interp, (ClientData) mainWindow);
}
