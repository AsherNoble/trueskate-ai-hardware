# Mini header concept renderings

AI-generated visual explanations of the Mini-to-carrier socket connection.

- mini-views.png: component side, underside and profile.
- carrier-connection.png: exploded connection and seated contact cross-section.

These are concept illustrations, not dimensionally accurate CAD. Generated pin counts and locations are imperfect: the underside view does not faithfully depict all mating pins, and the exploded view does not reproduce the actual opposite-edge phase header or show both power pins. Do not assemble by these images.

Authoritative geometry: pcb/review/drawings/mini-drill-overlay.png. Current BOM: pcb/bom/bom-review.csv. The real assembly uses 15 contacts: a 2x5 control header, an opposite-edge 1x3 phase header, and two individual VIN/GND pins. Carrier sockets match these and must have compatible mating heights. The two power contacts are separated by 4.953 mm. Power receptacle part selection remains pending in the BOM.

Sources used: the repository Mini side photograph, current populated carrier perspective, verified drill overlay and current BOM. Generic manufacturer reference: https://docs.simplefoc.com/mini_v1_connect_hardware . Current carrier geometry takes precedence over historical bench screw-terminal arrangements.
