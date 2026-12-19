from sqlalchemy import text

def event(db,org,actor,action,doc=None):
    db.execute(text("""INSERT INTO audit_events(organization_id,actor_id,action,document_id)
      VALUES(:org,:actor,:action,:doc)"""),{"org":org,"actor":actor,"action":action,"doc":doc})
