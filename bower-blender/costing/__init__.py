"""A costing set for a timber fabricator, made from a snapshot.

    analysis.py   reads a snapshot and measures every member the way a glulam bender prices it:
                  bending in each direction of the section, twist, pieces, cuts; and groups the
                  members into part types (shapes that are the same, or mirror images)
    hidden.py     orthographic line drawings of the swept members with hidden lines removed
    sheets.py     the drawing set, as a PDF of A3 sheets
    exports.py    the same geometry for CAD (DXF, Rhino 3dm) and the schedule (xlsx, csv)

Run by scripts/costing_set.py. No Blender. Needs numpy, scipy and matplotlib; the CAD and
spreadsheet files also need ezdxf, rhino3dm and openpyxl, and are skipped without them.

It reads a snapshot and changes nothing in it. What it draws is the snapshot's centre lines
swept to their sections: joints are counted and scheduled from the snapshot's joint schedule,
not cut into the drawings. Everything in a snapshot is concept geometry.
"""
