#ifndef OBD_DPI_PROGRAM_H
#define OBD_DPI_PROGRAM_H
#include <stddef.h>
#include <stdint.h>
/* Stable numeric representation. Never an arbitrary string or command line. */
enum obd_dpi_op { OBD_SPLIT=0, OBD_TLS_RECORD=1, OBD_DISORDER=2 };
enum obd_dpi_anchor { OBD_ABSOLUTE=0, OBD_SNI_START=1, OBD_SNI_MIDDLE=2, OBD_SNI_END=3 };
struct obd_dpi_step { uint8_t op, bytes, anchor; };
#define OBD_MAX_STEPS 11
#define OBD_MAX_ARGS  26
struct obd_dpi_program { struct obd_dpi_step steps[OBD_MAX_STEPS]; size_t count; uint8_t udp_fake; };
struct obd_dpi_argv { char tokens[OBD_MAX_STEPS][12]; char *args[OBD_MAX_ARGS]; int count; };
/* Output owns the strings. Only valid through the synchronous native parse. */
int obd_build_dpi_argv(const struct obd_dpi_program *,struct obd_dpi_argv *);
#endif
