"""Initial versioned schema for the MVP."""
from alembic import op
from sqlalchemy import Column, String, Text, Integer, JSON, ForeignKey, UniqueConstraint
revision='001'
down_revision=None
branch_labels=None
depends_on=None
def upgrade():
 op.create_table('users',Column('id',String,primary_key=True),Column('password',Text,nullable=False),Column('role',String,nullable=False),Column('station',String))
 op.create_table('stations',Column('id',String,primary_key=True),Column('name',String,nullable=False),Column('station_class',Integer,nullable=False),Column('group_id',String,nullable=False))
 op.create_table('periods',Column('id',String,primary_key=True))
 op.create_table('methods',Column('id',String,primary_key=True),Column('data',JSON,nullable=False))
 op.create_table('sessions',Column('id',String,primary_key=True),Column('user_id',String,ForeignKey('users.id'),nullable=False),Column('expires',String,nullable=False))
 op.create_table('indicators',Column('id',Integer,primary_key=True),Column('station',String,ForeignKey('stations.id'),nullable=False),Column('period',String,ForeignKey('periods.id'),nullable=False),Column('method',String,ForeignKey('methods.id'),nullable=False),Column('criterion',String,nullable=False),Column('data',JSON,nullable=False),UniqueConstraint('station','period','criterion','method'))
 op.create_table('events',Column('id',Integer,primary_key=True),Column('station',String,ForeignKey('stations.id'),nullable=False),Column('period',String,ForeignKey('periods.id'),nullable=False),Column('data',JSON,nullable=False))
 op.create_table('batches',Column('id',Integer,primary_key=True),Column('digest',String,nullable=False,unique=True),Column('data',JSON,nullable=False))
 op.create_table('audit',Column('id',Integer,primary_key=True),Column('data',JSON,nullable=False))
 op.create_table('results',Column('id',Integer,primary_key=True),Column('station',String,ForeignKey('stations.id'),nullable=False),Column('period',String,ForeignKey('periods.id'),nullable=False),Column('method',String,ForeignKey('methods.id'),nullable=False),Column('data',JSON,nullable=False))
def downgrade():
 for name in ['results','audit','batches','events','indicators','sessions','methods','periods','stations','users']:op.drop_table(name)
